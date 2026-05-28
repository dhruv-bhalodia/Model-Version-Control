from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MetricIn(BaseModel):
    metric_name: str
    metric_value: float
    split: str = "validation"


class VersionCreate(BaseModel):
    artifact_uri: str
    artifact_hash: str
    artifact_size: int
    artifact_format: str
    commit_message: str
    author: str
    dataset_name: str | None = None
    dataset_version: str | None = None
    metrics: list[MetricIn] = []
    hyperparameters: dict = {}
    features: list[str] = []
    environment: dict = {}
    parent_version_id: str | None = None


class VersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_number: int
    version_tag: str | None
    commit_message: str
    author: str
    artifact_hash: str
    artifact_format: str
    artifact_size: int
    metrics: dict
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str
    description: str = ""
    created_by: str


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    created_at: datetime
    created_by: str


class MetricDiffResponse(BaseModel):
    name: str
    v1: float | None
    v2: float | None
    delta: float | None
    is_regression: bool | None


class DiffResponse(BaseModel):
    metrics: list[MetricDiffResponse]
    features_added: list[str]
    features_removed: list[str]
    hyperparams_changed: dict
    is_precision_recall_tradeoff: bool
    regression_count: int
    improvement_count: int


class RollbackRequest(BaseModel):
    target_version: str
    reason: str
    performed_by: str
    from_version: str = "latest"


class LabelIngestion(BaseModel):
    version_id: str
    prediction_ids: list[str]
    labels: list[int | float]
