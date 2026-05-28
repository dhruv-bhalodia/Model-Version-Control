"""
mlvc demo script — runs the full workflow end-to-end.

Usage:
    # Start infrastructure first:
    docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres minio redis
    alembic upgrade head

    # Then run:
    python demo.py

What this demonstrates:
  1. Initialize a project
  2. Train and commit 5 model versions with metrics
  3. View version history (mlvc log)
  4. Diff two versions (mlvc diff)
  5. Simulate a rollback with reason
  6. Show anomaly detection firing on a bad commit
  7. Show the lineage via mlvc log --format tree
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
from sklearn.datasets import make_classification
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

# ── Config ───────────────────────────────────────────────────────────────────

PROJECT = "fraud_detector_demo"
os.environ.setdefault("MLVC_PROJECT", PROJECT)
os.environ.setdefault("MLVC_DATABASE_URL", "postgresql://mlvc:localpass@localhost:5432/mlvc")
os.environ.setdefault("MLVC_S3_BUCKET", "mlvc-local-dev")
os.environ.setdefault("AWS_ENDPOINT_URL", "http://localhost:9000")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "minioadmin")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "minioadmin")

MLVC = [sys.executable, "-m", "mlvc.cli.main"]


# ── Helpers ──────────────────────────────────────────────────────────────────

def run(cmd: list[str], check: bool = True) -> str:
    result = subprocess.run(
        MLVC + cmd,
        capture_output=False,
        text=True,
        check=check,
    )
    return result.stdout


def section(title: str) -> None:
    width = 60
    print(f"\n{'─' * width}")
    print(f"  {title}")
    print(f"{'─' * width}")


def train_model(seed: int, n_estimators: int = 50, model_class=RandomForestClassifier):
    X, y = make_classification(
        n_samples=2000,
        n_features=20,
        n_informative=10,
        random_state=seed,
    )
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42)

    if model_class == LogisticRegression:
        model = LogisticRegression(C=1.0, max_iter=500, random_state=seed)
    elif model_class == GradientBoostingClassifier:
        model = GradientBoostingClassifier(n_estimators=n_estimators, random_state=seed)
    else:
        model = RandomForestClassifier(n_estimators=n_estimators, random_state=seed)

    model.fit(X_train, y_train)
    y_pred = model.predict(X_val)

    return model, {
        "accuracy": round(accuracy_score(y_val, y_pred), 4),
        "f1": round(f1_score(y_val, y_pred), 4),
        "precision": round(precision_score(y_val, y_pred), 4),
        "recall": round(recall_score(y_val, y_pred), 4),
    }


# ── Demo ─────────────────────────────────────────────────────────────────────

def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # ── Step 1: Init ──────────────────────────────────────────────────
        section("Step 1 — Initialize project")

        # Ensure S3 bucket exists
        import boto3
        s3 = boto3.client("s3", endpoint_url=os.environ["AWS_ENDPOINT_URL"])
        try:
            s3.create_bucket(Bucket=os.environ["MLVC_S3_BUCKET"])
        except Exception:
            pass

        from mlvc.core.commit_manager import CommitManager
        manager = CommitManager.from_config()
        manager.init_project(name=PROJECT, description="Fraud detection demo project")
        print(f"  Initialized project: {PROJECT}")

        # ── Step 2: Commit 5 versions ─────────────────────────────────────
        section("Step 2 — Commit 5 model versions")

        commits = [
            (RandomForestClassifier, 42,  50,  "Initial fraud detector — RandomForest baseline",     "transactions_Q4_2024"),
            (RandomForestClassifier, 7,   100, "Increased n_estimators, more trees = better recall", "transactions_Q4_2024"),
            (GradientBoostingClassifier, 0, 80, "Switch to GradientBoosting — better on minority class", "transactions_Q1_2025"),
            (GradientBoostingClassifier, 1, 80, "Retrained on Q1 2025 data after merchant category drift", "transactions_Q1_2025"),
            (LogisticRegression, 0, 0,   "Experiment: LogisticRegression for interpretability", "transactions_Q1_2025"),
        ]

        versions = []
        for i, (cls, seed, n_est, message, dataset) in enumerate(commits, start=1):
            model, metrics = train_model(seed=seed, n_estimators=n_est or 50, model_class=cls)
            path = tmpdir / f"model_v{i}.pkl"
            joblib.dump(model, path)

            version = manager.commit(
                model_path=path,
                message=message,
                project_name=PROJECT,
                author="demo_user",
                metrics=metrics,
                dataset_name=dataset,
                hyperparameters={"n_estimators": n_est or 0, "model_class": cls.__name__},
                features=[f"feature_{j}" for j in range(20)],
            )
            versions.append(version)
            print(f"  ✓ v{version.version_number}  acc={metrics['accuracy']}  f1={metrics['f1']}  — {message[:55]}")

        # ── Step 3: mlvc log ──────────────────────────────────────────────
        section("Step 3 — Version history (mlvc log)")
        run(["log", "--project", PROJECT])

        # ── Step 4: mlvc log --format tree ───────────────────────────────
        section("Step 4 — Tree view (mlvc log --format tree)")
        run(["log", "--project", PROJECT, "--format", "tree"])

        # ── Step 5: mlvc diff v1 v3 ───────────────────────────────────────
        section("Step 5 — Diff v1 vs v3 (RF baseline → GradientBoosting)")
        run(["diff", "1", "3", "--project", PROJECT])

        # ── Step 6: mlvc diff v4 v5 (precision-recall tradeoff) ──────────
        section("Step 6 — Diff v4 vs v5 (expect precision/recall tradeoff?)")
        run(["diff", "4", "5", "--project", PROJECT])

        # ── Step 7: mlvc show v3 ──────────────────────────────────────────
        section("Step 7 — Show version details (mlvc show v3)")
        run(["show", "3", "--project", PROJECT, "--hyperparams"])

        # ── Step 8: Rollback ──────────────────────────────────────────────
        section("Step 8 — Rollback v5 → v4 (LogReg experiment failed)")
        run([
            "rollback", "4",
            "--project", PROJECT,
            "--reason", "LogisticRegression v5 has lower recall — GradientBoosting v4 was better in production",
            "--author", "demo_user",
        ])

        # ── Step 9: Deploy v4 ─────────────────────────────────────────────
        section("Step 9 — Mark v4 as deployed")
        run(["deploy", "4", "--project", PROJECT, "--env", "production", "--author", "demo_user"])

        # ── Step 10: Anomaly detection ────────────────────────────────────
        section("Step 10 — Anomaly detection (committing a terrible model)")
        X, y = make_classification(n_samples=500, random_state=0)
        bad_model = LogisticRegression(C=0.00001, max_iter=10).fit(X, y)
        bad_path = tmpdir / "bad_model.pkl"
        joblib.dump(bad_model, bad_path)

        version = manager.commit(
            model_path=bad_path,
            message="Experiment with heavy regularization (expect anomaly warning)",
            project_name=PROJECT,
            author="demo_user",
            metrics={"accuracy": 0.51, "f1": 0.30},
        )
        print(f"\n  Committed v{version.version_number} — check for anomaly warning above ↑")

        # ── Step 11: Query (keyword fallback) ────────────────────────────
        section("Step 11 — Natural language query (keyword fallback)")
        run(["query", "rollback", "--project", PROJECT])

        # ── Done ──────────────────────────────────────────────────────────
        section("Demo complete")
        print(f"""
  Project  : {PROJECT}
  Versions : 6 committed
  Rollbacks: 1 recorded (v5 → v4)
  Deployed : v4 → production

  Next steps:
    mlvc log --project {PROJECT}
    mlvc show latest --project {PROJECT}
    mlvc query "best model before the rollback" --project {PROJECT}

  Open the dashboard:
    docker compose -f docker-compose.yml -f docker-compose.dev.yml up dashboard -d
    # → http://localhost:3000
""")


if __name__ == "__main__":
    main()
