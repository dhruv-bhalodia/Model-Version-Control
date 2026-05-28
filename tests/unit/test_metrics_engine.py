import pytest
from mlvc.core.metrics_engine import MetricsEngine


def test_improvement_detected():
    engine = MetricsEngine()
    v1 = {"accuracy": 0.85, "f1": 0.80}
    v2 = {"accuracy": 0.92, "f1": 0.88}
    result = engine.compare_metric_dicts(v1, v2)
    assert result.improvement_count == 2
    assert result.regression_count == 0


def test_regression_detected():
    engine = MetricsEngine()
    v1 = {"accuracy": 0.92, "recall": 0.91}
    v2 = {"accuracy": 0.80, "recall": 0.75}
    result = engine.compare_metric_dicts(v1, v2)
    assert result.regression_count == 2
    assert result.improvement_count == 0


def test_precision_recall_tradeoff_not_flagged_as_regression():
    engine = MetricsEngine()
    v1 = {"precision": 0.85, "recall": 0.92}
    v2 = {"precision": 0.91, "recall": 0.81}
    result = engine.compare_metric_dicts(v1, v2)
    assert result.is_precision_recall_tradeoff is True
    assert result.regression_count == 0


def test_missing_metric_in_one_version():
    engine = MetricsEngine()
    v1 = {"accuracy": 0.90}
    v2 = {"accuracy": 0.92, "f1": 0.88}
    result = engine.compare_metric_dicts(v1, v2)
    missing = [m for m in result.metrics if m.name == "f1"]
    assert missing[0].v1 is None
    assert missing[0].delta is None


def test_lower_is_better_metric_regression():
    engine = MetricsEngine()
    v1 = {"mse": 0.05}
    v2 = {"mse": 0.12}
    result = engine.compare_metric_dicts(v1, v2)
    assert result.metrics[0].is_regression is True


def test_anomaly_detection():
    engine = MetricsEngine()
    baseline = {"mean": 0.92, "std_dev": 0.01, "min_value": 0.90, "max_value": 0.94}
    assert engine.check_anomaly("accuracy", 0.85, baseline) is True
    assert engine.check_anomaly("accuracy", 0.93, baseline) is False


def test_anomaly_detection_zero_std():
    engine = MetricsEngine()
    baseline = {"mean": 0.95, "std_dev": 0.0, "min_value": 0.95, "max_value": 0.95}
    # Should not raise; returns False when std_dev < 0.001
    assert engine.check_anomaly("accuracy", 0.80, baseline) is False
