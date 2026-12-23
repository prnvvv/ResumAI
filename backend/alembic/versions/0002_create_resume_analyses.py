"""create resume_analyses table

Revision ID: 0002_resume_analyses
Revises: 0001_resume_documents
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_resume_analyses"
down_revision: str | None = "0001_resume_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "resume_analyses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "document_id",
            sa.String(length=36),
            sa.ForeignKey("resume_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("resume_quality_score", sa.Float(), nullable=True),
        sa.Column("job_compatibility_score", sa.Float(), nullable=True),
        sa.Column("ats_compatibility_score", sa.Float(), nullable=True),
        sa.Column("report", sa.JSON(), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("rubric_version", sa.String(length=32), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_analyses_user_id", "resume_analyses", ["user_id"])
    op.create_index("ix_resume_analyses_input_hash", "resume_analyses", ["input_hash"])
    op.create_index(
        "ix_resume_analyses_document_id_created_at",
        "resume_analyses",
        ["document_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_resume_analyses_document_id_created_at", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_input_hash", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_user_id", table_name="resume_analyses")
    op.drop_table("resume_analyses")
