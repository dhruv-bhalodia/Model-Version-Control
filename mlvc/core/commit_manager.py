from __future__ import annotations

import importlib.metadata
import os
import platform
import sys
from pathlib import Path

from mlvc.core.baseline_tracker import BaselineTracker
from mlvc.core.format_detector import detect_format
from mlvc.storage.artifact_store import ArtifactStore
from mlvc.storage.metadata_store import MetadataStore, ModelVersion


class CommitManager:
    def __init__(self, artifact_store: ArtifactStore, metadata_store: MetadataStore):
        self.artifacts = artifact_store
        self.db = metadata_store
        self.baselines = BaselineTracker(metadata_store)

    @classmethod
    def from_config(cls) -> "CommitManager":
        return cls(
            artifact_store=ArtifactStore.from_config(),
            metadata_store=MetadataStore.from_config(),
        )

    def init_project(self, name: str, description: str = "", author: str = "") -> dict:
        """Register project in DB and create .mlvc/config.json."""
        import json
        from datetime import datetime, timezone

        project = self.db.create_project(
            name=name,
            description=description,
            created_by=author or os.environ.get("USER", "unknown"),
        )

        config_dir = Path(".mlvc")
        config_dir.mkdir(exist_ok=True)
        config_path = config_dir / "config.json"
        config_path.write_text(json.dumps({
            "project": name,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2))

        return {"project": project, "config_path": str(config_path)}

    def commit(
        self,
        model_path: str | Path,
        message: str,
        project_name: str,
        author: str = "",
        metrics: dict | None = None,
        dataset_name: str | None = None,
        dataset_version: str | None = None,
        hyperparameters: dict | None = None,
        features: list | None = None,
        parent_version_id: str | None = None,
        feature_stats: dict | None = None,
    ) -> ModelVersion:
        model_path = Path(model_path)
        author = author or os.environ.get("USER", "unknown")

        artifact_format = detect_format(model_path)
        artifact_size = model_path.stat().st_size

        project = self.db.get_project_by_name(project_name)
        environment = self._capture_environment()

        artifact_hash, artifact_uri = self.artifacts.upload(model_path)
        existing = self.db.check_duplicate_hash(project.id, artifact_hash)

        version = self.db.create_version(
            project_id=project.id,
            artifact_hash=artifact_hash,
            artifact_uri=artifact_uri,
            artifact_size=artifact_size,
            artifact_format=artifact_format,
            commit_message=message,
            author=author,
            parent_version_id=parent_version_id,
            dataset_name=dataset_name,
            dataset_version=dataset_version,
            hyperparameters=hyperparameters or {},
            features=features or [],
            environment=environment,
            metrics=metrics or {},
            feature_stats=feature_stats,
        )

        self.baselines.update(project.id)

        version.duplicate_of = existing
        return version

    # Packages relevant to ML reproducibility — everything else is noise in the DB
    _TRACKED_PACKAGES = {
        "numpy", "pandas", "scikit-learn", "scipy", "torch", "tensorflow",
        "keras", "xgboost", "lightgbm", "catboost", "transformers", "datasets",
        "tokenizers", "accelerate", "peft", "joblib", "mlvc",
    }

    def _capture_environment(self) -> dict:
        env = {
            "python_version": sys.version,
            "platform": platform.platform(),
        }
        try:
            packages = {
                dist.metadata["Name"]: dist.version
                for dist in importlib.metadata.distributions()
                if dist.metadata.get("Name") and dist.metadata["Name"].lower() in self._TRACKED_PACKAGES
            }
            env["packages"] = packages
        except Exception:
            pass
        return env
