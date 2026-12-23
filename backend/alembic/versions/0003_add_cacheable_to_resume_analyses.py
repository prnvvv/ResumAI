"""add cacheable flag to resume_analyses

Revision ID: 0003_analysis_cacheable
Revises: 0002_resume_analyses
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_analysis_cacheable"
down_revision: str | None = "0002_resume_analyses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "resume_analyses",
        sa.Column("cacheable", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("resume_analyses", "cacheable")
