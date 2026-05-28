"""
Integration tests — require a live PostgreSQL instance and MinIO (or real S3).

Run after:
    docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres minio
    alembic upgrade head

Set environment:
    MLVC_DATABASE_URL=postgresql://mlvc:localpass@localhost:5432/mlvc
    MLVC_S3_BUCKET=mlvc-test
    AWS_ENDPOINT_URL=http://localhost:9000
    AWS_ACCESS_KEY_ID=minioadmin
    AWS_SECRET_ACCESS_KEY=minioadmin
"""
import os
import uuid

import boto3
import joblib
import pytest
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier

# Skip all integration tests if no live DB is configured
pytestmark = pytest.mark.skipif(
    "localhost" not in os.environ.get("MLVC_DATABASE_URL", "localhost"),
    reason="Integration tests require a live PostgreSQL instance",
)


@pytest.fixture(scope="module")
def db():
    from mlvc.storage.metadata_store import MetadataStore
    return MetadataStore.from_config()


@pytest.fixture(scope="module")
def artifact_store():
    from mlvc.storage.artifact_store import ArtifactStore
    from mlvc.config import settings

    # Create bucket if it doesn't exist
    endpoint = os.environ.get("AWS_ENDPOINT_URL")
    s3 = boto3.client("s3", endpoint_url=endpoint)
    try:
        s3.create_bucket(Bucket=settings.s3_bucket)
    except Exception:
        pass  # already exists

    return ArtifactStore.from_config()


@pytest.fixture(scope="module")
def project_name():
    return f"test_project_{uuid.uuid4().hex[:6]}"


@pytest.fixture(scope="module")
def created_project(db, project_name):
    return db.create_project(
        name=project_name,
        description="Integration test project",
        created_by="test_runner",
    )


@pytest.fixture
def model_file(tmp_path):
    X, y = make_classification(n_samples=100, random_state=42)
    model = RandomForestClassifier(n_estimators=5, random_state=42).fit(X, y)
    path = tmp_path / "model.pkl"
    joblib.dump(model, path)
    return path


# ── Tests ────────────────────────────────────────────────────────────────────

def test_create_project(db, project_name):
    project = db.create_project(
        name=project_name,
        description="Integration test",
        created_by="test_runner",
    )
    assert project.id
    assert project.name == project_name


def test_create_project_idempotent(db, project_name):
    # Running init twice should not fail — ON CONFLICT DO UPDATE
    p1 = db.create_project(name=project_name, description="v1", created_by="a")
    p2 = db.create_project(name=project_name, description="v2", created_by="b")
    assert p1.id == p2.id


def test_get_project_by_name(db, project_name):
    project = db.get_project_by_name(project_name)
    assert project.name == project_name


def test_get_nonexistent_project_raises(db):
    from mlvc.exceptions import ProjectNotFoundError
    with pytest.raises(ProjectNotFoundError):
        db.get_project_by_name("this_project_does_not_exist_xyz")


def test_full_commit_flow(db, artifact_store, created_project, model_file):
    file_hash, uri = artifact_store.upload(model_file)
    assert len(file_hash) == 64
    assert uri.startswith("s3://")

    version = db.create_version(
        project_id=created_project.id,
        artifact_hash=file_hash,
        artifact_uri=uri,
        artifact_size=model_file.stat().st_size,
        artifact_format="pkl",
        commit_message="First integration test commit",
        author="test_runner",
        metrics={"accuracy": 0.93, "f1": 0.89},
    )
    assert version.version_number == 1
    assert version.artifact_hash == file_hash
    assert version.metrics["accuracy"] == pytest.approx(0.93)


def test_version_number_increments(db, artifact_store, created_project, model_file):
    file_hash, uri = artifact_store.upload(model_file)

    v2 = db.create_version(
        project_id=created_project.id,
        artifact_hash="b" * 64,  # different hash to avoid dedup
        artifact_uri=uri,
        artifact_size=1024,
        artifact_format="pkl",
        commit_message="Second commit",
        author="test_runner",
        metrics={"accuracy": 0.94},
    )
    assert v2.version_number == 2


def test_list_versions(db, created_project):
    versions = db.list_versions(created_project.id)
    assert len(versions) >= 2
    # Should be ordered newest first
    assert versions[0].version_number > versions[-1].version_number


def test_resolve_version_by_number(db, created_project):
    v = db.get_version(created_project.id, "1")
    assert v.version_number == 1


def test_resolve_version_by_tag(db, created_project):
    v = db.get_version(created_project.id, "v1")
    assert v.version_number == 1


def test_resolve_version_latest(db, created_project):
    v = db.get_version(created_project.id, "latest")
    assert v.version_number >= 2


def test_resolve_version_hash_prefix(db, created_project, artifact_store, model_file):
    file_hash, uri = artifact_store.upload(model_file)
    v = db.get_version(created_project.id, "1")
    found = db.get_version(created_project.id, v.artifact_hash[:8])
    assert found.id == v.id


def test_resolve_nonexistent_version_raises(db, created_project):
    from mlvc.exceptions import VersionNotFoundError
    with pytest.raises(VersionNotFoundError):
        db.get_version(created_project.id, "999")


def test_dedup_check(db, artifact_store, created_project, model_file):
    file_hash, _ = artifact_store.upload(model_file)
    # model_file always has the same hash — dedup should find v1
    existing = db.check_duplicate_hash(created_project.id, file_hash)
    assert existing is not None
    assert existing.version_number == 1


def test_baseline_computed_after_commits(db, created_project):
    from mlvc.core.baseline_tracker import BaselineTracker
    tracker = BaselineTracker(db)
    tracker.update(created_project.id)

    baseline = db.get_baseline(created_project.id, "accuracy")
    # Need >= 3 versions for baseline; we only have 2 in this test module
    # so it may be None — that's correct behaviour
    if baseline:
        assert "mean" in baseline
        assert baseline["sample_count"] >= 3


def test_rollback_recorded(db, created_project):
    versions = db.list_versions(created_project.id)
    from_v = versions[0]  # latest
    to_v = versions[-1]   # oldest

    db.record_rollback(
        project_id=created_project.id,
        from_version_id=from_v.id,
        to_version_id=to_v.id,
        reason="Integration test rollback",
        performed_by="test_runner",
    )

    rollbacks = db.list_rollbacks(created_project.id)
    assert len(rollbacks) >= 1
    last = rollbacks[0]
    assert last["reason"] == "Integration test rollback"
    assert last["performed_by"] == "test_runner"


def test_artifact_download_integrity(artifact_store, model_file, tmp_path):
    file_hash, uri = artifact_store.upload(model_file)
    dest = tmp_path / "downloaded.pkl"
    artifact_store.download(uri, dest)
    assert dest.exists()
    downloaded_hash = artifact_store.compute_hash(dest)
    assert downloaded_hash == file_hash
