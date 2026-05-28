from __future__ import annotations

from dataclasses import dataclass

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score


@dataclass
class SliceMetric:
    slice_column: str
    slice_value: str
    sample_count: int
    split: str
    accuracy: float | None = None
    f1: float | None = None
    precision: float | None = None
    recall: float | None = None


def evaluate_slices(
    model_path: str,
    dataset_path: str,
    target_column: str,
    slice_columns: list[str],
    feature_columns: list[str],
    split: str = "validation",
    min_samples: int = 30,
) -> tuple[list[SliceMetric], list[str]]:
    """Returns (slice_metrics, warnings)."""
    model = joblib.load(model_path)
    df = pd.read_csv(dataset_path)

    missing = [c for c in feature_columns + [target_column] if c not in df.columns]
    if missing:
        raise ValueError(f"Columns not found in dataset: {missing}")

    X = df[feature_columns]
    y_true = df[target_column]
    y_pred = model.predict(X)

    results: list[SliceMetric] = []
    warnings: list[str] = []
    filtered_count = 0

    for col in slice_columns:
        if col not in df.columns:
            warnings.append(f"Slice column '{col}' not found in dataset — skipped")
            continue
        for value in df[col].unique():
            mask = df[col] == value
            count = int(mask.sum())
            if count < min_samples:
                filtered_count += 1
                continue
            sm = SliceMetric(
                slice_column=col,
                slice_value=str(value),
                sample_count=count,
                split=split,
                accuracy=accuracy_score(y_true[mask], y_pred[mask]),
                f1=f1_score(y_true[mask], y_pred[mask], average="weighted", zero_division=0),
                precision=precision_score(y_true[mask], y_pred[mask], average="weighted", zero_division=0),
                recall=recall_score(y_true[mask], y_pred[mask], average="weighted", zero_division=0),
            )
            results.append(sm)

    if filtered_count:
        warnings.append(f"{filtered_count} slices filtered: insufficient samples (<{min_samples})")

    return results, warnings
