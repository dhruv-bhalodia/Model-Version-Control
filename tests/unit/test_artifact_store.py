import pytest
from moto import mock_aws
import boto3
from pathlib import Path

from mlvc.storage.artifact_store import ArtifactStore
from mlvc.exceptions import ArtifactError


@mock_aws
def test_upload_and_dedup(tmp_path):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="test-bucket")
    store = ArtifactStore(bucket="test-bucket")

    f = tmp_path / "model.pkl"
    f.write_bytes(b"fake model content")

    hash1, uri1 = store.upload(f)
    hash2, uri2 = store.upload(f)  # second upload — should be deduped

    assert hash1 == hash2
    assert uri1 == uri2
    assert len(hash1) == 64  # SHA-256 hex


@mock_aws
def test_upload_empty_file_raises(tmp_path):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="test-bucket")
    store = ArtifactStore(bucket="test-bucket")

    f = tmp_path / "empty.pkl"
    f.write_bytes(b"")

    with pytest.raises(ArtifactError, match="empty"):
        store.upload(f)


@mock_aws
def test_download_integrity_check(tmp_path):
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="test-bucket")
    store = ArtifactStore(bucket="test-bucket")

    src = tmp_path / "model.pkl"
    src.write_bytes(b"real model content here")
    file_hash, uri = store.upload(src)

    dest = tmp_path / "downloaded.pkl"
    store.download(uri, dest)
    assert dest.exists()
    assert dest.read_bytes() == src.read_bytes()


@mock_aws
def test_compute_hash_deterministic(tmp_path):
    store = ArtifactStore(bucket="test-bucket")
    f = tmp_path / "a.pkl"
    f.write_bytes(b"same content")
    h1 = store.compute_hash(f)
    h2 = store.compute_hash(f)
    assert h1 == h2
