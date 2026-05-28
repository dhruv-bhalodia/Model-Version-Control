from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

HIGHER_IS_BETTER = {"accuracy", "f1", "precision", "recall", "auc_roc", "r2", "ap"}
LOWER_IS_BETTER = {"mse", "mae", "rmse", "log_loss", "error_rate", "loss"}


@dataclass
class MetricDiff:
    name: str
    v1: float | None
    v2: float | None
    delta: float | None
    is_regression: bool | None  # None means direction unknown


@dataclass
class DiffResult:
    metrics: list[MetricDiff]
    features_added: set[str]
    features_removed: set[str]
    hyperparams_changed: dict[str, tuple]
    is_precision_recall_tradeoff: bool = False

    @property
    def regression_count(self) -> int:
        return sum(1 for m in self.metrics if m.is_regression)

    @property
    def improvement_count(self) -> int:
        return sum(1 for m in self.metrics if m.is_regression is False and m.delta is not None)


class MetricsEngine:
    def compare_metric_dicts(self, v1_metrics: dict, v2_metrics: dict) -> DiffResult:
        all_names = sorted(set(v1_metrics) | set(v2_metrics))
        metric_diffs = []

        for name in all_names:
            val1 = v1_metrics.get(name)
            val2 = v2_metrics.get(name)
            if val1 is None or val2 is None:
                metric_diffs.append(MetricDiff(name=name, v1=val1, v2=val2, delta=None, is_regression=None))
                continue
            delta = val2 - val1
            if name in HIGHER_IS_BETTER:
                is_regression = delta < -0.005
            elif name in LOWER_IS_BETTER:
                is_regression = delta > 0.005
            else:
                is_regression = None
            metric_diffs.append(MetricDiff(name=name, v1=val1, v2=val2, delta=delta, is_regression=is_regression))

        tradeoff = self._detect_precision_recall_tradeoff(v1_metrics, v2_metrics)
        if tradeoff:
            for m in metric_diffs:
                if m.name in ("precision", "recall"):
                    m.is_regression = False

        return DiffResult(
            metrics=metric_diffs,
            features_added=set(),
            features_removed=set(),
            hyperparams_changed={},
            is_precision_recall_tradeoff=tradeoff,
        )

    def compare_versions(self, v1, v2) -> DiffResult:
        result = self.compare_metric_dicts(v1.metrics, v2.metrics)

        v1_features = set(v1.features)
        v2_features = set(v2.features)
        result.features_added = v2_features - v1_features
        result.features_removed = v1_features - v2_features

        all_keys = set(v1.hyperparameters) | set(v2.hyperparameters)
        for key in all_keys:
            val1 = v1.hyperparameters.get(key)
            val2 = v2.hyperparameters.get(key)
            if val1 != val2:
                result.hyperparams_changed[key] = (val1, val2)

        return result

    def check_anomaly(self, metric_name: str, value: float, baseline: dict) -> bool:
        """Return True if value is outside 2σ of historical baseline."""
        std = baseline.get("std_dev", 0)
        if std < 0.001:
            return False
        mean = baseline["mean"]
        return abs(value - mean) > 2 * std

    @staticmethod
    def _detect_precision_recall_tradeoff(v1: dict, v2: dict) -> bool:
        p1, p2 = v1.get("precision"), v2.get("precision")
        r1, r2 = v1.get("recall"), v2.get("recall")
        if None in (p1, p2, r1, r2):
            return False
        precision_up = (p2 - p1) > 0.005
        recall_down = (r2 - r1) < -0.005
        return precision_up and recall_down
