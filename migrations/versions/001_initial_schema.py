"""initial_schema

Revision ID: 001
Revises:
Create Date: 2026-05-20
"""
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name        TEXT NOT NULL UNIQUE,
            description TEXT,
            drift_config JSONB NOT NULL DEFAULT '{"psi_threshold": 0.20, "ks_threshold": 0.15}',
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            created_by  TEXT NOT NULL
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS model_versions (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            project_id      UUID NOT NULL REFERENCES projects(id),
            version_number  INTEGER NOT NULL,
            version_tag     TEXT,
            artifact_hash   TEXT NOT NULL,
            artifact_uri    TEXT NOT NULL,
            artifact_size   BIGINT NOT NULL,
            artifact_format TEXT NOT NULL,
            commit_message  TEXT NOT NULL,
            author          TEXT NOT NULL,
            parent_version_id UUID REFERENCES model_versions(id),
            dataset_name    TEXT,
            dataset_version TEXT,
            dataset_uri     TEXT,
            hyperparameters JSONB NOT NULL DEFAULT '{}',
            features        JSONB NOT NULL DEFAULT '[]',
            environment     JSONB NOT NULL DEFAULT '{}',
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            deleted_at      TIMESTAMPTZ,
            UNIQUE(project_id, version_number)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS metrics (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            version_id   UUID NOT NULL REFERENCES model_versions(id),
            metric_name  TEXT NOT NULL,
            metric_value FLOAT NOT NULL,
            split        TEXT NOT NULL DEFAULT 'validation',
            recorded_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE(version_id, metric_name, split)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS slice_metrics (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            version_id   UUID NOT NULL REFERENCES model_versions(id),
            metric_name  TEXT NOT NULL,
            metric_value FLOAT NOT NULL,
            slice_column TEXT NOT NULL,
            slice_value  TEXT NOT NULL,
            sample_count INTEGER NOT NULL,
            split        TEXT NOT NULL DEFAULT 'validation',
            recorded_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS metric_baselines (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            project_id   UUID NOT NULL REFERENCES projects(id),
            metric_name  TEXT NOT NULL,
            split        TEXT NOT NULL,
            mean         FLOAT NOT NULL,
            std_dev      FLOAT NOT NULL,
            min_value    FLOAT NOT NULL,
            max_value    FLOAT NOT NULL,
            sample_count INTEGER NOT NULL,
            computed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE(project_id, metric_name, split)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS deployments (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            version_id  UUID NOT NULL REFERENCES model_versions(id),
            project_id  UUID NOT NULL REFERENCES projects(id),
            environment TEXT NOT NULL DEFAULT 'production',
            deployed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deployed_by TEXT NOT NULL,
            retired_at  TIMESTAMPTZ,
            notes       TEXT
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS rollbacks (
            id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            project_id       UUID NOT NULL REFERENCES projects(id),
            from_version_id  UUID NOT NULL REFERENCES model_versions(id),
            to_version_id    UUID NOT NULL REFERENCES model_versions(id),
            reason           TEXT NOT NULL,
            performed_by     TEXT NOT NULL,
            performed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS drift_events (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            version_id   UUID NOT NULL REFERENCES model_versions(id),
            project_id   UUID NOT NULL REFERENCES projects(id),
            drift_type   TEXT NOT NULL,
            feature_name TEXT,
            test_name    TEXT NOT NULL,
            test_value   FLOAT NOT NULL,
            threshold    FLOAT NOT NULL,
            detected_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            resolved_at  TIMESTAMPTZ,
            alert_sent   BOOLEAN NOT NULL DEFAULT false
        )
    """)

    # Indexes
    op.execute("CREATE INDEX IF NOT EXISTS idx_versions_project ON model_versions(project_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_versions_hash ON model_versions(artifact_hash)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_metrics_version ON metrics(version_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_slice_metrics_version ON slice_metrics(version_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_drift_version ON drift_events(version_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_drift_project_time ON drift_events(project_id, detected_at DESC)")


def downgrade() -> None:
    for table in [
        "drift_events", "rollbacks", "deployments", "metric_baselines",
        "slice_metrics", "metrics", "model_versions", "projects",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
