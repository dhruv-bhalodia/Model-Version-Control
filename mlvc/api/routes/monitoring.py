"""Ground truth label ingestion and drift event endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from mlvc.api.auth import verify_api_key
from mlvc.api.schemas import LabelIngestion
from mlvc.exceptions import ProjectNotFoundError
from mlvc.storage.metadata_store import MetadataStore

router = APIRouter(prefix="/api/v1", tags=["monitoring"])


def get_db() -> MetadataStore:
    return MetadataStore.from_config()


@router.post("/labels")
def ingest_labels(
    body: LabelIngestion,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    """
    Ingest ground truth labels for past predictions.
    Used for concept drift detection (rolling labeled accuracy).
    """
    if len(body.prediction_ids) != len(body.labels):
        raise HTTPException(status_code=422, detail="prediction_ids and labels must have the same length")

    try:
        with db.conn() as conn:
            with conn.begin():
                for pred_id, label in zip(body.prediction_ids, body.labels):
                    conn.execute(
                        text("""
                            INSERT INTO ground_truth_labels (prediction_id, version_id, label, received_at)
                            VALUES (:pred_id, :version_id, :label, now())
                            ON CONFLICT (prediction_id) DO NOTHING
                        """),
                        {"pred_id": pred_id, "version_id": body.version_id, "label": label},
                    )
        _compute_concept_drift(db, body.version_id)
        return {"status": "ok", "ingested": len(body.labels)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/projects/{project_name}/drift")
def list_drift_events(
    project_name: str,
    db: MetadataStore = Depends(get_db),
    _=Depends(verify_api_key),
):
    try:
        proj = db.get_project_by_name(project_name)
        with db.conn() as conn:
            rows = conn.execute(
                text("""
                    SELECT de.*, mv.version_number
                    FROM drift_events de
                    JOIN model_versions mv ON mv.id = de.version_id
                    WHERE de.project_id = :pid
                    ORDER BY de.detected_at DESC
                    LIMIT 100
                """),
                {"pid": proj.id},
            ).fetchall()
        return [
            {
                "id": str(r.id),
                "version_number": r.version_number,
                "drift_type": r.drift_type,
                "feature_name": r.feature_name,
                "test_name": r.test_name,
                "test_value": r.test_value,
                "threshold": r.threshold,
                "detected_at": r.detected_at.isoformat(),
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
            }
            for r in rows
        ]
    except ProjectNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


def _compute_concept_drift(db: MetadataStore, version_id: str) -> None:
    """
    Compute rolling accuracy from labeled predictions and record concept drift
    if it drops more than `accuracy_drop_threshold` from the deployment baseline.
    """
    from mlvc.config import settings

    try:
        with db.conn() as conn:
            # Get the deployment baseline accuracy for this version
            baseline_row = conn.execute(
                text("""
                    SELECT m.metric_value
                    FROM metrics m
                    WHERE m.version_id = :vid AND m.metric_name = 'accuracy' AND m.split = 'validation'
                    LIMIT 1
                """),
                {"vid": version_id},
            ).fetchone()
            if not baseline_row:
                return

            baseline_accuracy = baseline_row[0]

            # Compute rolling accuracy from the last 7 days of labeled data
            rolling_row = conn.execute(
                text("""
                    SELECT
                        COUNT(*) as total,
                        SUM(CASE WHEN pl.predicted = gtl.label THEN 1 ELSE 0 END) as correct
                    FROM ground_truth_labels gtl
                    JOIN prediction_log pl ON pl.id = gtl.prediction_id
                    WHERE gtl.version_id = :vid
                      AND gtl.received_at >= now() - interval '7 days'
                """),
                {"vid": version_id},
            ).fetchone()

            if not rolling_row or rolling_row.total < 50:
                return  # not enough data

            rolling_accuracy = rolling_row.correct / rolling_row.total
            drop = baseline_accuracy - rolling_accuracy

            if drop > settings.accuracy_drop_threshold:
                with conn.begin():
                    # Get project_id
                    proj_row = conn.execute(
                        text("SELECT project_id FROM model_versions WHERE id = :vid"),
                        {"vid": version_id},
                    ).fetchone()
                    conn.execute(
                        text("""
                            INSERT INTO drift_events
                              (version_id, project_id, drift_type, test_name, test_value, threshold)
                            VALUES (:vid, :pid, 'concept_drift', 'rolling_accuracy', :val, :threshold)
                        """),
                        {
                            "vid": version_id,
                            "pid": str(proj_row[0]),
                            "val": rolling_accuracy,
                            "threshold": baseline_accuracy - settings.accuracy_drop_threshold,
                        },
                    )
    except Exception:
        pass  # best-effort
