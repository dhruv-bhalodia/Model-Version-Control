"""feature_stats column on model_versions

Revision ID: 003
Revises: 002
Create Date: 2026-05-24
"""
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE model_versions
        ADD COLUMN IF NOT EXISTS feature_stats JSONB DEFAULT NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE model_versions DROP COLUMN IF EXISTS feature_stats")
