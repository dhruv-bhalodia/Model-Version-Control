"""ground_truth_tables

Revision ID: 002
Revises: 001
Create Date: 2026-05-20
"""
from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS prediction_log (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            version_id   UUID NOT NULL REFERENCES model_versions(id),
            project_id   UUID NOT NULL REFERENCES projects(id),
            predicted    FLOAT NOT NULL,
            inputs_hash  TEXT,          -- SHA-256 of input features for dedup
            logged_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS ground_truth_labels (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            prediction_id UUID NOT NULL REFERENCES prediction_log(id),
            version_id    UUID NOT NULL REFERENCES model_versions(id),
            label         FLOAT NOT NULL,
            received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE(prediction_id)
        )
    """)

    op.execute("CREATE INDEX IF NOT EXISTS idx_gtl_version ON ground_truth_labels(version_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_gtl_received ON ground_truth_labels(received_at DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_predlog_version ON prediction_log(version_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS ground_truth_labels CASCADE")
    op.execute("DROP TABLE IF EXISTS prediction_log CASCADE")
