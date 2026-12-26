from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utcnow


def _json_type() -> JSON:
    """JSON on SQLite, JSONB on PostgreSQL (Supabase)."""
    return JSON().with_variant(JSONB(astext_type=Text()), "postgresql")


class Resume(Base):
    """User-owned resume created in the resume builder.

    The resume row holds identity, ownership, lifecycle status and a pointer to
    the current snapshot. Flexible content lives in ``resume_data``.
    """

    __tablename__ = "resumes"
    __table_args__ = (
        Index("ix_resumes_user_id_updated_at", "user_id", "updated_at"),
        Index("ix_resumes_user_id_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resume_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    current_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    data: Mapped[ResumeData | None] = relationship(
        back_populates="resume",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    versions: Mapped[list[ResumeVersion]] = relationship(
        back_populates="resume",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ResumeData(Base):
    """Current state of one resume (exactly one row per resume)."""

    __tablename__ = "resume_data"
    __table_args__ = (UniqueConstraint("resume_id", name="uq_resume_data_resume_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    resume_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    preferences: Mapped[dict[str, Any]] = mapped_column(_json_type(), nullable=False)
    instructions: Mapped[list[dict[str, Any]]] = mapped_column(_json_type(), nullable=False)
    original_content: Mapped[dict[str, Any]] = mapped_column(_json_type(), nullable=False)
    section_configuration: Mapped[dict[str, Any]] = mapped_column(_json_type(), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    resume: Mapped[Resume] = relationship(back_populates="data")


class ResumeVersion(Base):
    """Immutable historical snapshot of a resume's saved state."""

    __tablename__ = "resume_versions"
    __table_args__ = (
        UniqueConstraint("resume_id", "version_number", name="uq_resume_versions_resume_version"),
        Index("ix_resume_versions_resume_id_version_number", "resume_id", "version_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    resume_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(_json_type(), nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    resume: Mapped[Resume] = relationship(back_populates="versions")


class UserInputHistory(Base):
    """Per-user, per-field recently used values for input suggestions."""

    __tablename__ = "user_input_history"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "field_key", "value", name="uq_user_input_history_user_field_value"
        ),
        Index(
            "ix_user_input_history_user_field_last_used",
            "user_id",
            "field_key",
            "last_used_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field_key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
