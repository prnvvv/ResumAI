from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.config import Settings
from app.database.base import as_utc
from app.database.models.resume_builder import ResumeVersion
from app.database.repositories.resume_builder_repository import ResumeBuilderRepository
from app.schemas.resume_builder_schema import (
    InstructionItem,
    OriginalContent,
    ResumePreferences,
    ResumeSnapshot,
    ResumeVersionDetail,
    ResumeVersionItem,
    ResumeVersionListResponse,
    SectionConfiguration,
)


def build_snapshot(
    *,
    resume_name: str,
    status: str,
    preferences: ResumePreferences,
    instructions: list[InstructionItem],
    content: OriginalContent,
    section_configuration: SectionConfiguration,
) -> ResumeSnapshot:
    return ResumeSnapshot.model_validate(
        {
            "resume_name": resume_name,
            "status": status,
            "preferences": preferences.model_dump(mode="json"),
            "instructions": [item.model_dump(mode="json") for item in instructions],
            "original_content": content.model_dump(mode="json"),
            "section_configuration": section_configuration.model_dump(mode="json"),
        }
    )


def should_create_snapshot(
    *,
    repo: ResumeBuilderRepository,
    resume_id: str,
    new_revision: int,
    now: datetime,
    settings: Settings,
    force: bool = False,
) -> bool:
    """Avoid a snapshot on every keystroke while keeping bounded history."""
    if force:
        return True
    every_revisions = max(settings.resume_snapshot_every_revisions, 1)
    if new_revision % every_revisions == 0:
        return True
    latest = repo.get_latest_version(resume_id)
    if latest is None:
        return True
    created_at = latest.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    interval = timedelta(minutes=max(settings.resume_snapshot_interval_minutes, 1))
    return now - created_at >= interval


def snapshot_to_dict(snapshot: ResumeSnapshot) -> dict[str, Any]:
    return snapshot.model_dump(mode="json")


def version_to_item(version: ResumeVersion) -> ResumeVersionItem:
    return ResumeVersionItem(
        version_id=version.id,
        version_number=version.version_number,
        change_summary=version.change_summary,
        created_at=as_utc(version.created_at),
    )


def version_to_detail(version: ResumeVersion) -> ResumeVersionDetail:
    snapshot = ResumeSnapshot.model_validate(version.snapshot)
    return ResumeVersionDetail(
        version_id=version.id,
        version_number=version.version_number,
        change_summary=version.change_summary,
        created_at=as_utc(version.created_at),
        snapshot=snapshot,
    )


def version_list_response(versions: list[ResumeVersion], total: int) -> ResumeVersionListResponse:
    return ResumeVersionListResponse(
        items=[version_to_item(version) for version in versions],
        total=total,
    )
