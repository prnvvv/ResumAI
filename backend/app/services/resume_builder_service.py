from __future__ import annotations

import logging
import uuid
from datetime import datetime

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.core.config import Settings
from app.database.base import as_utc, utcnow
from app.database.models.resume_builder import (
    Resume,
    ResumeData,
    ResumeVersion,
)
from app.database.repositories.resume_builder_repository import ResumeBuilderRepository
from app.domain.resume_builder_errors import (
    ResumeNotFoundError,
    ResumePersistenceError,
    RevisionConflictError,
    VersionNotFoundError,
)
from app.schemas.resume_builder_schema import (
    DuplicateResumeRequest,
    InstructionItem,
    OriginalContent,
    RestoreVersionRequest,
    ResumeCreateRequest,
    ResumeDataResponse,
    ResumeListItem,
    ResumeListResponse,
    ResumePreferences,
    ResumeSnapshot,
    ResumeStatus,
    ResumeUpdateRequest,
    ResumeVersionDetail,
    ResumeVersionListResponse,
    SectionConfiguration,
)
from app.services.resume_builder_history import record_from_saved_resume
from app.services.resume_builder_sections import (
    normalize_section_configuration,
    validate_ready_for_generation,
)
from app.services.resume_builder_versions import (
    build_snapshot,
    should_create_snapshot,
    snapshot_to_dict,
    version_list_response,
    version_to_detail,
)

logger = logging.getLogger(__name__)

INITIAL_VERSION_SUMMARY = "Initial version"
MANUAL_VERSION_SUMMARY = "Saved version"
MAX_RESUME_NAME_LENGTH = 200


def _load_owned(session: Session, *, user_id: str, resume_id: str) -> tuple[Resume, ResumeData]:
    repo = ResumeBuilderRepository(session)
    try:
        resume = repo.get_resume_for_user(resume_id=resume_id, user_id=user_id)
        data = repo.get_data(resume_id) if resume is not None else None
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception("resume_builder.load_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be loaded. Please try again.") from exc
    if resume is None:
        raise ResumeNotFoundError()
    if data is None:
        logger.error("resume_builder.data_missing resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume data could not be loaded. Please try again.")
    return resume, data


def _validate_stored(
    data: ResumeData,
) -> tuple[ResumePreferences, list[InstructionItem], OriginalContent, SectionConfiguration]:
    try:
        preferences = ResumePreferences.model_validate(data.preferences)
        instructions = [InstructionItem.model_validate(item) for item in data.instructions]
        content = OriginalContent.model_validate(data.original_content)
        configuration = SectionConfiguration.model_validate(data.section_configuration)
    except Exception as exc:
        logger.exception("resume_builder.stored_payload_invalid resume_id=%s", data.resume_id)
        raise ResumePersistenceError(
            "The saved resume data could not be read. Please recreate the resume."
        ) from exc
    return preferences, instructions, content, configuration


def _build_response(
    *,
    repo: ResumeBuilderRepository,
    resume: Resume,
    preferences: ResumePreferences,
    instructions: list[InstructionItem],
    content: OriginalContent,
    configuration: SectionConfiguration,
    revision_number: int,
    updated_at: datetime,
) -> ResumeDataResponse:
    version_number: int | None = None
    if resume.current_version_id:
        version = repo.get_version_by_id(resume.current_version_id)
        if version is not None and version.resume_id == resume.id:
            version_number = version.version_number
        else:
            resume.current_version_id = None
    return ResumeDataResponse(
        resume_id=resume.id,
        resume_name=resume.resume_name,
        status=resume.status,
        preferences=preferences,
        instructions=instructions,
        original_content=content,
        section_configuration=configuration,
        revision_number=revision_number,
        current_version_id=resume.current_version_id,
        current_version_number=version_number,
        created_at=as_utc(resume.created_at),
        updated_at=as_utc(updated_at),
    )


def _response_from_stored(
    repo: ResumeBuilderRepository, resume: Resume, data: ResumeData
) -> ResumeDataResponse:
    preferences, instructions, content, configuration = _validate_stored(data)
    return _build_response(
        repo=repo,
        resume=resume,
        preferences=preferences,
        instructions=instructions,
        content=content,
        configuration=configuration,
        revision_number=data.revision_number,
        updated_at=max(as_utc(resume.updated_at), as_utc(data.updated_at)),
    )


def _snapshot_for(
    *,
    resume_name: str,
    status: str,
    preferences: ResumePreferences,
    instructions: list[InstructionItem],
    content: OriginalContent,
    configuration: SectionConfiguration,
) -> ResumeSnapshot:
    return build_snapshot(
        resume_name=resume_name,
        status=status,
        preferences=preferences,
        instructions=instructions,
        content=content,
        section_configuration=configuration,
    )


def _commit_or_503(session: Session, *, action: str, resume_id: str) -> None:
    try:
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception("resume_builder.%s_failed resume_id=%s", action, resume_id)
        raise ResumePersistenceError("The resume could not be saved. Please try again.") from exc


def _conflict_error(
    session: Session, *, resume_id: str, expected_revision: int
) -> RevisionConflictError:
    session.rollback()
    current = ResumeBuilderRepository(session).get_revision_number(resume_id)
    return RevisionConflictError(
        details={
            "expected_revision_number": expected_revision,
            "current_revision_number": current,
        }
    )


# ---- create ------------------------------------------------------------
def create_resume(
    session: Session,
    *,
    user: AuthenticatedUser,
    payload: ResumeCreateRequest,
    settings: Settings,
) -> ResumeDataResponse:
    """Create a new resume with revision 1 and its initial version snapshot."""
    configuration = normalize_section_configuration(
        payload.section_configuration, payload.original_content
    )
    if payload.status == "ready_for_generation":
        validate_ready_for_generation(payload.original_content)

    repo = ResumeBuilderRepository(session)
    now = utcnow()
    resume_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())
    snapshot = _snapshot_for(
        resume_name=payload.resume_name,
        status=payload.status,
        preferences=payload.preferences,
        instructions=payload.instructions,
        content=payload.original_content,
        configuration=configuration,
    )
    resume = Resume(
        id=resume_id,
        user_id=user.id,
        resume_name=payload.resume_name,
        status=payload.status,
        current_version_id=version_id,
        created_at=now,
        updated_at=now,
    )
    data = ResumeData(
        id=str(uuid.uuid4()),
        resume_id=resume_id,
        preferences=payload.preferences.model_dump(mode="json"),
        instructions=[item.model_dump(mode="json") for item in payload.instructions],
        original_content=payload.original_content.model_dump(mode="json"),
        section_configuration=configuration.model_dump(mode="json"),
        revision_number=1,
        updated_at=now,
    )
    version = ResumeVersion(
        id=version_id,
        resume_id=resume_id,
        version_number=1,
        snapshot=snapshot_to_dict(snapshot),
        change_summary=INITIAL_VERSION_SUMMARY,
        created_at=now,
    )
    try:
        repo.add_resume(resume)
        repo.flush()
        repo.add_data(data)
        repo.add_version(version)
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.create_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be saved. Please try again.") from exc

    record_from_saved_resume(
        session,
        user_id=user.id,
        content=payload.original_content,
        preferences=payload.preferences,
    )
    return _build_response(
        repo=repo,
        resume=resume,
        preferences=payload.preferences,
        instructions=payload.instructions,
        content=payload.original_content,
        configuration=configuration,
        revision_number=1,
        updated_at=now,
    )


# ---- read --------------------------------------------------------------
def list_resumes(
    session: Session,
    *,
    user: AuthenticatedUser,
    include_archived: bool,
    limit: int,
    offset: int,
) -> ResumeListResponse:
    repo = ResumeBuilderRepository(session)
    try:
        rows, total = repo.list_resumes_for_user(
            user_id=user.id,
            include_archived=include_archived,
            limit=limit,
            offset=offset,
        )
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception("resume_builder.list_failed user_id=%s", user.id)
        raise ResumePersistenceError("The resumes could not be loaded. Please try again.") from exc
    return ResumeListResponse(
        items=[
            ResumeListItem(
                resume_id=row.resume.id,
                resume_name=row.resume.resume_name,
                status=row.resume.status,
                revision_number=row.revision_number,
                current_version_number=row.version_number,
                created_at=as_utc(row.resume.created_at),
                updated_at=as_utc(row.resume.updated_at),
            )
            for row in rows
        ],
        total=total,
    )


def get_resume(session: Session, *, user: AuthenticatedUser, resume_id: str) -> ResumeDataResponse:
    resume, data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    return _response_from_stored(ResumeBuilderRepository(session), resume, data)


# ---- update ------------------------------------------------------------
def update_resume(
    session: Session,
    *,
    user: AuthenticatedUser,
    resume_id: str,
    payload: ResumeUpdateRequest,
    settings: Settings,
) -> ResumeDataResponse:
    """Save resume changes with optimistic concurrency and snapshot policy."""
    resume, data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    stored_preferences, stored_instructions, stored_content, stored_configuration = (
        _validate_stored(data)
    )

    current_revision = data.revision_number
    expected_revision = (
        payload.expected_revision_number
        if payload.expected_revision_number is not None
        else current_revision
    )
    if expected_revision != current_revision:
        raise RevisionConflictError(
            details={
                "expected_revision_number": expected_revision,
                "current_revision_number": current_revision,
            }
        )

    preferences = payload.preferences or stored_preferences
    instructions = payload.instructions if payload.instructions is not None else stored_instructions
    content = payload.original_content or stored_content
    raw_configuration = (
        payload.section_configuration
        if payload.section_configuration is not None
        else stored_configuration
    )
    configuration = normalize_section_configuration(raw_configuration, content)
    resume_name = payload.resume_name if payload.resume_name is not None else resume.resume_name
    status: ResumeStatus = payload.status if payload.status is not None else resume.status  # type: ignore[assignment]
    if status == "ready_for_generation":
        validate_ready_for_generation(content)

    new_revision = current_revision + 1
    now = utcnow()
    updated_preferences_json = preferences.model_dump(mode="json")
    updated_instructions_json = [item.model_dump(mode="json") for item in instructions]
    updated_content_json = content.model_dump(mode="json")
    updated_config_json = configuration.model_dump(mode="json")

    values = {
        "preferences": updated_preferences_json,
        "instructions": updated_instructions_json,
        "original_content": updated_content_json,
        "section_configuration": updated_config_json,
        "revision_number": new_revision,
        "updated_at": now,
    }
    try:
        updated_rows = repo.update_data_if_revision(
            data_id=data.id, expected_revision=expected_revision, values=values
        )
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.update_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be saved. Please try again.") from exc
    if updated_rows == 0:
        raise _conflict_error(session, resume_id=resume_id, expected_revision=expected_revision)

    resume.resume_name = resume_name
    resume.status = status
    resume.updated_at = now

    snapshot_needed = payload.create_version or should_create_snapshot(
        repo=repo,
        resume_id=resume_id,
        new_revision=new_revision,
        now=now,
        settings=settings,
        force=payload.create_version,
    )
    try:
        if snapshot_needed:
            version_number = repo.next_version_number(resume_id)
            snapshot = _snapshot_for(
                resume_name=resume_name,
                status=status,
                preferences=preferences,
                instructions=instructions,
                content=content,
                configuration=configuration,
            )
            version_id = str(uuid.uuid4())
            if payload.change_summary and payload.change_summary.strip():
                summary = payload.change_summary.strip()
            elif payload.create_version:
                summary = MANUAL_VERSION_SUMMARY
            else:
                summary = f"Autosaved revision {new_revision}"
            repo.add_version(
                ResumeVersion(
                    id=version_id,
                    resume_id=resume_id,
                    version_number=version_number,
                    snapshot=snapshot_to_dict(snapshot),
                    change_summary=summary,
                    created_at=now,
                )
            )
            resume.current_version_id = version_id
            repo.flush()
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.update_commit_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be saved. Please try again.") from exc

    record_from_saved_resume(session, user_id=user.id, content=content, preferences=preferences)
    return _build_response(
        repo=repo,
        resume=resume,
        preferences=preferences,
        instructions=instructions,
        content=content,
        configuration=configuration,
        revision_number=new_revision,
        updated_at=now,
    )


# ---- archive / delete --------------------------------------------------
def archive_resume(
    session: Session, *, user: AuthenticatedUser, resume_id: str
) -> ResumeDataResponse:
    resume, data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    now = utcnow()
    resume.status = "archived"
    resume.updated_at = now
    try:
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.archive_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be archived. Please try again.") from exc
    return _response_from_stored(repo, resume, data)


def delete_resume(session: Session, *, user: AuthenticatedUser, resume_id: str) -> None:
    resume, _data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    try:
        repo.delete_resume(resume)
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.delete_failed resume_id=%s", resume_id)
        raise ResumePersistenceError("The resume could not be deleted. Please try again.") from exc


# ---- duplicate ---------------------------------------------------------
def duplicate_resume(
    session: Session,
    *,
    user: AuthenticatedUser,
    resume_id: str,
    payload: DuplicateResumeRequest,
) -> ResumeDataResponse:
    source, source_data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    preferences, instructions, content, stored_configuration = _validate_stored(source_data)
    configuration = normalize_section_configuration(stored_configuration, content)
    new_name = (
        payload.resume_name
        if payload.resume_name is not None
        else f"{source.resume_name} (Copy)"[:MAX_RESUME_NAME_LENGTH]
    )
    status: ResumeStatus = "draft"
    now = utcnow()
    new_resume_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())
    snapshot = _snapshot_for(
        resume_name=new_name,
        status=status,
        preferences=preferences,
        instructions=instructions,
        content=content,
        configuration=configuration,
    )
    resume = Resume(
        id=new_resume_id,
        user_id=user.id,
        resume_name=new_name,
        status=status,
        current_version_id=version_id,
        created_at=now,
        updated_at=now,
    )
    data = ResumeData(
        id=str(uuid.uuid4()),
        resume_id=new_resume_id,
        preferences=preferences.model_dump(mode="json"),
        instructions=[item.model_dump(mode="json") for item in instructions],
        original_content=content.model_dump(mode="json"),
        section_configuration=configuration.model_dump(mode="json"),
        revision_number=1,
        updated_at=now,
    )
    version = ResumeVersion(
        id=version_id,
        resume_id=new_resume_id,
        version_number=1,
        snapshot=snapshot_to_dict(snapshot),
        change_summary=INITIAL_VERSION_SUMMARY,
        created_at=now,
    )
    try:
        repo.add_resume(resume)
        repo.flush()
        repo.add_data(data)
        repo.add_version(version)
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.duplicate_failed source_resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume could not be duplicated. Please try again."
        ) from exc

    record_from_saved_resume(session, user_id=user.id, content=content, preferences=preferences)
    return _build_response(
        repo=repo,
        resume=resume,
        preferences=preferences,
        instructions=instructions,
        content=content,
        configuration=configuration,
        revision_number=1,
        updated_at=now,
    )


# ---- versions ----------------------------------------------------------
def list_versions(
    session: Session,
    *,
    user: AuthenticatedUser,
    resume_id: str,
    limit: int,
    offset: int,
) -> ResumeVersionListResponse:
    resume, _data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    try:
        versions, total = repo.list_versions(resume_id=resume.id, limit=limit, offset=offset)
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.versions_list_failed resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume versions could not be loaded. Please try again."
        ) from exc
    return version_list_response(versions, total)


def get_version(
    session: Session,
    *,
    user: AuthenticatedUser,
    resume_id: str,
    version_id: str,
) -> ResumeVersionDetail:
    resume, _data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    try:
        version = repo.get_version(resume_id=resume.id, version_id=version_id)
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.version_get_failed resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume version could not be loaded. Please try again."
        ) from exc
    if version is None:
        raise VersionNotFoundError()
    try:
        return version_to_detail(version)
    except Exception as exc:
        logger.exception(
            "resume_builder.version_snapshot_invalid resume_id=%s version_id=%s",
            resume_id,
            version_id,
        )
        raise ResumePersistenceError("The saved resume version could not be read.") from exc


def restore_version(
    session: Session,
    *,
    user: AuthenticatedUser,
    resume_id: str,
    version_id: str,
    payload: RestoreVersionRequest | None,
    settings: Settings,
) -> ResumeDataResponse:
    """Restore a snapshot as a new revision and a new version (history preserved)."""
    resume, data = _load_owned(session, user_id=user.id, resume_id=resume_id)
    repo = ResumeBuilderRepository(session)
    try:
        source_version = repo.get_version(resume_id=resume.id, version_id=version_id)
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.restore_load_failed resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume version could not be loaded. Please try again."
        ) from exc
    if source_version is None:
        raise VersionNotFoundError()
    try:
        snapshot = ResumeSnapshot.model_validate(source_version.snapshot)
    except Exception as exc:
        logger.exception(
            "resume_builder.restore_snapshot_invalid resume_id=%s version_id=%s",
            resume_id,
            version_id,
        )
        raise ResumePersistenceError("The saved resume version could not be restored.") from exc

    configuration = normalize_section_configuration(
        snapshot.section_configuration, snapshot.original_content
    )
    restored_status: ResumeStatus = "draft" if snapshot.status == "archived" else snapshot.status
    if restored_status == "ready_for_generation":
        validate_ready_for_generation(snapshot.original_content)

    current_revision = data.revision_number
    expected_revision = (
        payload.expected_revision_number
        if payload is not None and payload.expected_revision_number is not None
        else current_revision
    )
    if expected_revision != current_revision:
        raise RevisionConflictError(
            details={
                "expected_revision_number": expected_revision,
                "current_revision_number": current_revision,
            }
        )

    new_revision = current_revision + 1
    now = utcnow()
    values = {
        "preferences": snapshot.preferences.model_dump(mode="json"),
        "instructions": [item.model_dump(mode="json") for item in snapshot.instructions],
        "original_content": snapshot.original_content.model_dump(mode="json"),
        "section_configuration": configuration.model_dump(mode="json"),
        "revision_number": new_revision,
        "updated_at": now,
    }
    try:
        updated_rows = repo.update_data_if_revision(
            data_id=data.id, expected_revision=expected_revision, values=values
        )
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.restore_failed resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume version could not be restored. Please try again."
        ) from exc
    if updated_rows == 0:
        raise _conflict_error(session, resume_id=resume_id, expected_revision=expected_revision)

    try:
        version_number = repo.next_version_number(resume_id)
        restored_snapshot = _snapshot_for(
            resume_name=snapshot.resume_name,
            status=restored_status,
            preferences=snapshot.preferences,
            instructions=snapshot.instructions,
            content=snapshot.original_content,
            configuration=configuration,
        )
        new_version_id = str(uuid.uuid4())
        repo.add_version(
            ResumeVersion(
                id=new_version_id,
                resume_id=resume_id,
                version_number=version_number,
                snapshot=snapshot_to_dict(restored_snapshot),
                change_summary=f"Restored from version {source_version.version_number}",
                created_at=now,
            )
        )
        resume.resume_name = snapshot.resume_name
        resume.status = restored_status
        resume.current_version_id = new_version_id
        resume.updated_at = now
        repo.flush()
        repo.commit()
    except SQLAlchemyError as exc:
        repo.rollback()
        logger.exception("resume_builder.restore_commit_failed resume_id=%s", resume_id)
        raise ResumePersistenceError(
            "The resume version could not be restored. Please try again."
        ) from exc

    record_from_saved_resume(
        session,
        user_id=user.id,
        content=snapshot.original_content,
        preferences=snapshot.preferences,
    )
    return _build_response(
        repo=repo,
        resume=resume,
        preferences=snapshot.preferences,
        instructions=snapshot.instructions,
        content=snapshot.original_content,
        configuration=configuration,
        revision_number=new_revision,
        updated_at=now,
    )
