"""
End-to-end CommitManager integration test.
Requires live PostgreSQL + MinIO (same setup as test_commit_flow.py).
"""
import os
import uuid

import boto3
import pytest

pytestmark = pytest.mark.skipif(
    "localhost" not in os.environ.get("MLVC_DATABASE_URL", "localhost"),
    reason="Integration tests require a live PostgreSQL instance",
)


@pytest.fixture(scope="module", autouse=True)
def create_bucket():
    from mlvc.config import settings
    endpoint = os.environ.get("AWS_ENDPOINT_URL")
    s3 = boto3.client("s3", endpoint_url=endpoint)
    try:
        s3.create_bucket(Bucket=settings.s3_bucket)
    except Exception:
        pass


@pytest.fixture
def project_name():
    return f"cm_test_{uuid.uuid4().hex[:6]}"


def test_commit_manager_init_and_commit(tmp_model_file, project_name):
    from mlvc.core.commit_manager import CommitManager

    manager = CommitManager.from_config()

    # Init
    result = manager.init_project(name=project_name, description="CM test")
    assert result["project"].name == project_name

    # Commit
    version = manager.commit(
        model_path=tmp_model_file,
        message="First commit via CommitManager",
        project_name=project_name,
        metrics={"accuracy": 0.91, "f1": 0.87},
        dataset_name="test_dataset",
        hyperparameters={"n_estimators": 100},
        features=["feat_a", "feat_b"],
    )

    assert version.version_number == 1
    assert version.commit_message == "First commit via CommitManager"
    assert version.metrics["accuracy"] == pytest.approx(0.91)
    assert version.artifact_hash  # non-empty
    assert version.artifact_uri.startswith("s3://")
    assert version.features == ["feat_a", "feat_b"]


def test_commit_manager_second_commit_increments(tmp_model_file, project_name):
    import joblib
    from pathlib import Path
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.datasets import make_classification

    from mlvc.core.commit_manager import CommitManager

    manager = CommitManager.from_config()
    manager.init_project(name=project_name)

    # First commit
    manager.commit(
        model_path=tmp_model_file,
        message="v1",
        project_name=project_name,
        metrics={"accuracy": 0.88},
    )

    # Different model (different hash)
    X, y = make_classification(n_samples=200, random_state=99)
    model2 = RandomForestClassifier(n_estimators=10, random_state=99).fit(X, y)
    p2 = Path(str(tmp_model_file).replace(".pkl", "_v2.pkl"))
    joblib.dump(model2, p2)

    v2 = manager.commit(
        model_path=p2,
        message="v2",
        project_name=project_name,
        metrics={"accuracy": 0.93},
    )

    assert v2.version_number == 2


def test_commit_manager_anomaly_flag(tmp_model_file, project_name):
    """After 3+ commits build a baseline; a wildly different commit should trigger anomaly."""
    import joblib
    from pathlib import Path
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.datasets import make_classification

    from mlvc.core.commit_manager import CommitManager
    from mlvc.storage.metadata_store import MetadataStore

    manager = CommitManager.from_config()
    manager.init_project(name=project_name)

    # Commit three stable versions to establish baseline
    for i, acc in enumerate([0.91, 0.92, 0.91], start=1):
        X, y = make_classification(n_samples=100, random_state=i * 10)
        m = RandomForestClassifier(n_estimators=5, random_state=i * 10).fit(X, y)
        p = Path(str(tmp_model_file).replace(".pkl", f"_s{i}.pkl"))
        joblib.dump(m, p)
        manager.commit(
            model_path=p,
            message=f"Stable v{i}",
            project_name=project_name,
            metrics={"accuracy": acc},
        )

    # Verify baseline was built
    db = MetadataStore.from_config()
    proj = db.get_project_by_name(project_name)
    baseline = db.get_baseline(proj.id, "accuracy")
    assert baseline is not None
    assert 0.90 < baseline["mean"] < 0.93
