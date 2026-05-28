"""Drift detector service — run as a standalone process (Phase 3)."""
from __future__ import annotations

import json
import logging

import pandas as pd

from mlvc.config import settings
from mlvc.storage.metadata_store import MetadataStore

log = logging.getLogger(__name__)


class DriftDetector:
    def __init__(self, window_size: int = 1000):
        self.window_size = window_size
        self.buffers: dict[str, list] = {}
        self.reference_distributions: dict[str, pd.DataFrame] = {}
        self.db = MetadataStore.from_config()

    def run(self) -> None:
        from mlvc.monitoring.kafka_consumer import KafkaConsumerBase

        consumer = KafkaConsumerBase(
            topics=["mlvc.predictions"],
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id="mlvc-drift-detector",
        )
        log.info("Drift detector started, consuming mlvc.predictions")
        consumer.run(self._handle)

    def _handle(self, event: dict) -> None:
        version_id = event["version_id"]
        if version_id not in self.buffers:
            self.buffers[version_id] = []
            ref = self._load_reference(version_id)
            if ref is not None:
                self.reference_distributions[version_id] = ref

        self.buffers[version_id].append(event.get("inputs", {}))

        if len(self.buffers[version_id]) >= self.window_size:
            self._evaluate(version_id)
            self.buffers[version_id] = []

    def _evaluate(self, version_id: str) -> None:
        from evidently.metrics import DataDriftMetric
        from evidently.report import Report

        ref = self.reference_distributions.get(version_id)
        if ref is None:
            return

        current = pd.DataFrame(self.buffers[version_id])
        if current.empty:
            return

        report = Report(metrics=[DataDriftMetric()])
        try:
            report.run(reference_data=ref, current_data=current)
            result = report.as_dict()
            drift_cols = result["metrics"][0]["result"].get("drift_by_columns", {})
            for feature, stats in drift_cols.items():
                if stats.get("drift_detected"):
                    self._record_and_alert(version_id, feature, stats)
        except Exception as e:
            log.warning(f"Drift evaluation failed for {version_id}: {e}")

    def _record_and_alert(self, version_id: str, feature: str, stats: dict) -> None:
        from mlvc.monitoring.alerts import send_slack_alert

        log.warning(f"Drift detected in {version_id}: {feature} — {stats}")
        alert_sent = bool(settings.slack_webhook_url)
        try:
            project_id = self.db.get_project_id_for_version(version_id) or version_id

            self.db.record_drift_event(
                version_id=version_id,
                project_id=project_id,
                drift_type="data_drift",
                feature_name=feature,
                test_name=stats.get("stattest_name", "unknown"),
                test_value=stats.get("drift_score", 0.0),
                threshold=stats.get("threshold", 0.0),
                alert_sent=alert_sent,
            )
        except Exception as e:
            log.error(f"Failed to record drift event: {e}")

        if alert_sent:
            send_slack_alert(settings.slack_webhook_url, version_id, feature, stats)

    def _load_reference(self, version_id: str) -> pd.DataFrame | None:
        try:
            stats = self.db.get_feature_stats(version_id)
            if stats is None:
                return None
            return pd.DataFrame(stats["data"], columns=stats["columns"])
        except Exception as e:
            log.warning(f"Could not load reference distribution for {version_id}: {e}")
            return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    DriftDetector().run()
