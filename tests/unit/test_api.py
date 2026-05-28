"""
API unit tests — mock the MetadataStore so no live DB is needed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from mlvc.api.app import app
from mlvc.storage.metadata_store import ModelVersion, Project

TEST_API_KEY = "dev-api-key-change-in-production"
HEADERS = {"X-API-Key": TEST_API_KEY}

_now = datetime.now(timezone.utc)


def _make_project() -> Project:
    return Project(
        id=str(uuid4()),
        name="fraud_detector",
        description="Test project",
        created_at=_now,
        created_by="test",
    )


def _make_version(num: int = 1, metrics: dict | None = None) -> ModelVersion:
    return ModelVersion(
        id=str(uuid4()),
        project_id=str(uuid4()),
        version_number=num,
        version_tag=f"v{num}",
        artifact_hash="a" * 64,
        artifact_uri="s3://bucket/artifacts/aa/aaa",
        artifact_size=1024,
        artifact_format="pkl",
        commit_message="Initial commit",
        author="test",
        parent_version_id=None,
        dataset_name="transactions_Q1",
        dataset_version=None,
        dataset_uri=None,
        hyperparameters={},
        features=["feature_a", "feature_b"],
        environment={},
        created_at=_now,
        metrics=metrics or {"accuracy": 0.93, "f1": 0.89},
    )


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=True)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_projects(client):
    proj = _make_project()
    with patch("mlvc.api.routes.projects.MetadataStore.from_config") as mock_db:
        mock_db.return_value.list_projects.return_value = [proj]
        r = client.get("/api/v1/projects/", headers=HEADERS)
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["name"] == "fraud_detector"


def test_create_project(client):
    proj = _make_project()
    with patch("mlvc.api.routes.projects.MetadataStore.from_config") as mock_db:
        mock_db.return_value.create_project.return_value = proj
        r = client.post(
            "/api/v1/projects/",
            json={"name": "fraud_detector", "description": "Test", "created_by": "user"},
            headers=HEADERS,
        )
    assert r.status_code == 201
    assert r.json()["name"] == "fraud_detector"


def test_list_versions(client):
    proj = _make_project()
    v = _make_version()
    with patch("mlvc.api.routes.versions.MetadataStore.from_config") as mock_db:
        inst = mock_db.return_value
        inst.get_project_by_name.return_value = proj
        inst.list_versions.return_value = [v]
        r = client.get("/api/v1/projects/fraud_detector/versions/", headers=HEADERS)
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["version_number"] == 1
    assert data[0]["metrics"]["accuracy"] == pytest.approx(0.93)


def test_get_version(client):
    proj = _make_project()
    v = _make_version(num=3)
    with patch("mlvc.api.routes.versions.MetadataStore.from_config") as mock_db:
        inst = mock_db.return_value
        inst.get_project_by_name.return_value = proj
        inst.get_version.return_value = v
        r = client.get("/api/v1/projects/fraud_detector/versions/3", headers=HEADERS)
    assert r.status_code == 200
    assert r.json()["version_number"] == 3


def test_diff_versions(client):
    proj = _make_project()
    v1 = _make_version(num=1, metrics={"accuracy": 0.88, "f1": 0.84})
    v2 = _make_version(num=2, metrics={"accuracy": 0.93, "f1": 0.89})
    with patch("mlvc.api.routes.versions.MetadataStore.from_config") as mock_db:
        inst = mock_db.return_value
        inst.get_project_by_name.return_value = proj
        inst.get_version.side_effect = [v1, v2]
        r = client.get(
            "/api/v1/projects/fraud_detector/versions/1/diff/2",
            headers=HEADERS,
        )
    assert r.status_code == 200
    body = r.json()
    assert body["improvement_count"] == 2
    assert body["regression_count"] == 0
    assert body["is_precision_recall_tradeoff"] is False


def test_missing_api_key_rejected(client):
    r = client.get("/api/v1/projects/")
    # FastAPI returns 401 when the header is absent entirely, 403 for wrong key
    assert r.status_code in (401, 403)


def test_project_not_found(client):
    from mlvc.exceptions import ProjectNotFoundError
    with patch("mlvc.api.routes.versions.MetadataStore.from_config") as mock_db:
        mock_db.return_value.get_project_by_name.side_effect = ProjectNotFoundError("not found")
        r = client.get("/api/v1/projects/nonexistent/versions/", headers=HEADERS)
    assert r.status_code == 404
