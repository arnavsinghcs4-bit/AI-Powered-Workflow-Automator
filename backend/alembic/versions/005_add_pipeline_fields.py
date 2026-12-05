"""Add missing columns to pipelines: is_active, created_at.

Revision ID: 005_add_pipeline_fields
Revises: 004_credentials_llm_calls
Create Date: 2026-12-05

The ORM model (app/pipelines/models.py) has is_active and created_at columns
that were not created in migration 003. This migration adds them.
"""
import os

import sqlalchemy as sa
from alembic import op

revision = "005_add_pipeline_fields"
down_revision = "004_credentials_llm_calls"
branch_labels = None
depends_on = None

# Only run REVOKE commands on Supabase (identified by the presence of supabase.co in URL)
database_url = os.getenv("ALEMBIC_DATABASE_URL", os.getenv("SUPABASE_DIRECT_URL", ""))
IS_SUPABASE = "supabase.co" in database_url


def upgrade() -> None:
    """Add is_active and created_at columns to pipelines."""
    op.add_column(
        "pipelines",
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "pipelines",
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove is_active and created_at columns from pipelines."""
    op.drop_column("pipelines", "created_at")
    op.drop_column("pipelines", "is_active")
