import hashlib
from pathlib import Path

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.exceptions import ClientError, NoCredentialsError

from mlvc.exceptions import ArtifactError, IntegrityError


class ArtifactStore:
    def __init__(self, bucket: str, prefix: str = "artifacts", endpoint_url: str | None = None):
        self.bucket = bucket
        self.prefix = prefix
        self._s3 = None
        self._endpoint_url = endpoint_url

    @property
    def s3(self):
        if self._s3 is None:
            import os
            endpoint = self._endpoint_url or os.environ.get("AWS_ENDPOINT_URL")
            self._s3 = boto3.client("s3", endpoint_url=endpoint)
        return self._s3

    @classmethod
    def from_config(cls) -> "ArtifactStore":
        from mlvc.config import settings
        import os
        endpoint = os.environ.get("AWS_ENDPOINT_URL")
        return cls(bucket=settings.s3_bucket, endpoint_url=endpoint)

    def compute_hash(self, file_path: Path) -> str:
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def upload(self, file_path: Path) -> tuple[str, str]:
        """Upload model file, return (artifact_hash, artifact_uri). Deduplicates identical files."""
        if not file_path.exists():
            raise ArtifactError(f"File not found: {file_path}")
        if file_path.stat().st_size == 0:
            raise ArtifactError("Model file is empty")

        try:
            file_hash = self.compute_hash(file_path)
            s3_key = f"{self.prefix}/{file_hash[:2]}/{file_hash}"
            uri = f"s3://{self.bucket}/{s3_key}"

            if self._exists(s3_key):
                return file_hash, uri

            config = TransferConfig(
                multipart_threshold=100 * 1024 * 1024,
                multipart_chunksize=50 * 1024 * 1024,
                max_concurrency=4,
                use_threads=True,
            )
            self.s3.upload_file(
                str(file_path),
                self.bucket,
                s3_key,
                ExtraArgs={"Metadata": {"sha256": file_hash}},
                Config=config,
            )
            return file_hash, uri
        except NoCredentialsError:
            raise ArtifactError(
                "AWS credentials not found. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY "
                "or configure an IAM role."
            )
        except ClientError as e:
            raise ArtifactError(f"S3 upload failed: {e}") from e

    def download(self, artifact_uri: str, dest_path: Path) -> None:
        """Download and verify integrity via hash check."""
        s3_key = artifact_uri.replace(f"s3://{self.bucket}/", "")
        try:
            self.s3.download_file(self.bucket, s3_key, str(dest_path))
        except ClientError as e:
            raise ArtifactError(f"S3 download failed: {e}") from e

        downloaded_hash = self.compute_hash(dest_path)
        expected_hash = s3_key.split("/")[-1]
        if downloaded_hash != expected_hash:
            dest_path.unlink(missing_ok=True)
            raise IntegrityError(
                f"Hash mismatch after download: expected {expected_hash}, got {downloaded_hash}"
            )

    def _exists(self, s3_key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=s3_key)
            return True
        except ClientError:
            return False
