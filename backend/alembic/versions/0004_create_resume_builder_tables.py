"""create resume builder tables

Revision ID: 0004_resume_builder
Revises: 0003_analysis_cacheable
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_resume_builder"
down_revision: str | None = "0003_analysis_cacheable"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("resume_name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_version_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_index("ix_resumes_user_id_updated_at", "resumes", ["user_id", "updated_at"])
    op.create_index("ix_resumes_user_id_status", "resumes", ["user_id", "status"])

    op.create_table(
        "resume_data",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("preferences", _json_type(), nullable=False),
        sa.Column("instructions", _json_type(), nullable=False),
        sa.Column("original_content", _json_type(), nullable=False),
        sa.Column("section_configuration", _json_type(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resume_id", name="uq_resume_data_resume_id"),
    )

    op.create_table(
        "resume_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("snapshot", _json_type(), nullable=False),
        sa.Column("change_summary", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "resume_id", "version_number", name="uq_resume_versions_resume_version"
        ),
    )
    op.create_index(
        "ix_resume_versions_resume_id_version_number",
        "resume_versions",
        ["resume_id", "version_number"],
    )

    op.create_table(
        "user_input_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("field_key", sa.String(length=100), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usage_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "field_key", "value", name="uq_user_input_history_user_field_value"
        ),
    )
    op.create_index(
        "ix_user_input_history_user_field_last_used",
        "user_input_history",
        ["user_id", "field_key", "last_used_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_input_history_user_field_last_used", table_name="user_input_history")
    op.drop_table("user_input_history")
    op.drop_index("ix_resume_versions_resume_id_version_number", table_name="resume_versions")
    op.drop_table("resume_versions")
    op.drop_table("resume_data")
    op.drop_index("ix_resumes_user_id_status", table_name="resumes")
    op.drop_index("ix_resumes_user_id_updated_at", table_name="resumes")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
