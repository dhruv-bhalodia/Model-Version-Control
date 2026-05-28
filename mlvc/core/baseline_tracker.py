from __future__ import annotations

import numpy as np

from mlvc.storage.metadata_store import MetadataStore


class BaselineTracker:
    def __init__(self, db: MetadataStore):
        self.db = db

    def update(self, project_id: str, split: str = "validation") -> None:
        """Recompute and persist baselines for all metrics in this project."""
        metric_names = self.db.get_all_metric_names(project_id, split)
        for name in metric_names:
            values = self.db.get_all_metric_values(project_id, name, split)
            if len(values) < 3:
                continue
            arr = np.array(values, dtype=float)
            self.db.upsert_baseline(
                project_id=project_id,
                metric_name=name,
                split=split,
                mean=float(arr.mean()),
                std_dev=float(arr.std()),
                min_value=float(arr.min()),
                max_value=float(arr.max()),
                sample_count=len(values),
            )

    def get_anomalies(self, project_id: str, metrics: dict, split: str = "validation") -> list[tuple]:
        """Return list of metric names that fall outside 2σ of their historical baseline."""
        from mlvc.core.metrics_engine import MetricsEngine
        engine = MetricsEngine()
        anomalies = []
        for name, value in metrics.items():
            baseline = self.db.get_baseline(project_id, name, split)
            if baseline and engine.check_anomaly(name, value, baseline):
                anomalies.append((name, value, baseline))
        return anomalies
