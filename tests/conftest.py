import pytest
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.datasets import make_classification


@pytest.fixture
def tmp_model_file(tmp_path):
    X, y = make_classification(n_samples=100, random_state=42)
    model = RandomForestClassifier(n_estimators=5, random_state=42).fit(X, y)
    path = tmp_path / "model.pkl"
    joblib.dump(model, path)
    return path


@pytest.fixture
def sample_metrics():
    return {"accuracy": 0.93, "f1": 0.89, "precision": 0.90, "recall": 0.88}
