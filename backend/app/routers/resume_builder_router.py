from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.resume_builder_schema import (
    DuplicateResumeRequest,
    RestoreVersionRequest,
    ResumeCreateRequest,
    ResumeDataResponse,
    ResumeListResponse,
    ResumeUpdateRequest,
    ResumeVersionDetail,
    ResumeVersionListResponse,
)
from app.services import resume_builder_service as service

router = APIRouter(prefix="/resume-builder", tags=["resume-builder"])

SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
CurrentUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]


@router.post(
    "/resumes",
    response_model=ResumeDataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a resume draft",
    description=(
        "Creates a builder resume owned by the authenticated user with revision 1 "
        "and an initial version snapshot. Drafts may contain partial data."
    ),
    responses={
        401: {"description": "Missing or invalid bearer token."},
        422: {"description": "Validation failed for one or more fields."},
    },
)
def create_resume(
    payload: ResumeCreateRequest,
    session: SessionDep,
    settings: SettingsDep,
    user: CurrentUserDep,
) -> ResumeDataResponse:
    """Create a new resume owned by the caller."""
    return service.create_resume(session, user=user, payload=payload, settings=settings)


@router.get(
    "/resumes",
    response_model=ResumeListResponse,
    summary="List builder resumes",
    description=(
        "Returns the authenticated user's builder resumes, newest updated first. "
        "Archived resumes are hidden unless include_archived=true."
    ),
)
def list_resumes(
    session: SessionDep,
    user: CurrentUserDep,
    include_archived: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ResumeListResponse:
    """List resumes owned by the caller."""
    return service.list_resumes(
        session,
        user=user,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/resumes/{resume_id}",
    response_model=ResumeDataResponse,
    summary="Get a builder resume",
    description="Returns the current saved state for one resume owned by the caller.",
    responses={404: {"description": "Resume not found or not owned by caller."}},
)
def get_resume(
    resume_id: str,
    session: SessionDep,
    user: CurrentUserDep,
) -> ResumeDataResponse:
    """Load one owned resume."""
    return service.get_resume(session, user=user, resume_id=resume_id)


@router.put(
    "/resumes/{resume_id}",
    response_model=ResumeDataResponse,
    summary="Save a builder resume",
    description=(
        "Saves content, preferences, instructions, or section configuration. "
        "Optimistic concurrency: send expected_revision_number; stale revisions "
        "return 409 revision_conflict. Snapshots are created on create_version=true, "
        "every N revisions, or after the configured interval."
    ),
    responses={
        404: {"description": "Resume not found or not owned by caller."},
        409: {"description": "Revision conflict: expected_revision_number is stale."},
        422: {"description": "Validation failed for one or more fields."},
    },
)
def update_resume(
    resume_id: str,
    payload: ResumeUpdateRequest,
    session: SessionDep,
    settings: SettingsDep,
    user: CurrentUserDep,
) -> ResumeDataResponse:
    """Save resume changes for the caller."""
    return service.update_resume(
        session, user=user, resume_id=resume_id, payload=payload, settings=settings
    )


@router.delete(
    "/resumes/{resume_id}",
    response_model=ResumeDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive or permanently delete a builder resume",
    description=(
        "By default (archive=true) sets status to archived and returns the resume. "
        "With archive=false the resume, its data, and its versions are permanently deleted "
        "and 204 is returned."
    ),
    responses={
        200: {"description": "Resume archived."},
        204: {"description": "Resume permanently deleted."},
        404: {"description": "Resume not found or not owned by caller."},
    },
)
def delete_resume(
    resume_id: str,
    session: SessionDep,
    user: CurrentUserDep,
    archive: Annotated[bool, Query()] = True,
) -> ResumeDataResponse | Response:
    """Archive (default) or permanently delete an owned resume."""
    if archive:
        return service.archive_resume(session, user=user, resume_id=resume_id)
    service.delete_resume(session, user=user, resume_id=resume_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/resumes/{resume_id}/duplicate",
    response_model=ResumeDataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate a builder resume",
    description=(
        "Creates a new draft resume owned by the caller with copied content, "
        "preferences, instructions, and section configuration. Original history is untouched."
    ),
    responses={404: {"description": "Resume not found or not owned by caller."}},
)
def duplicate_resume(
    resume_id: str,
    session: SessionDep,
    user: CurrentUserDep,
    payload: DuplicateResumeRequest | None = None,
) -> ResumeDataResponse:
    """Create a copy of an owned resume as a new draft."""
    return service.duplicate_resume(
        session,
        user=user,
        resume_id=resume_id,
        payload=payload or DuplicateResumeRequest(),
    )


@router.get(
    "/resumes/{resume_id}/versions",
    response_model=ResumeVersionListResponse,
    summary="List resume version snapshots",
    description="Lists immutable snapshots for an owned resume, newest first.",
    responses={404: {"description": "Resume not found or not owned by caller."}},
)
def list_versions(
    resume_id: str,
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ResumeVersionListResponse:
    """List version snapshots for an owned resume."""
    return service.list_versions(
        session, user=user, resume_id=resume_id, limit=limit, offset=offset
    )


@router.get(
    "/resumes/{resume_id}/versions/{version_id}",
    response_model=ResumeVersionDetail,
    summary="Get one resume version snapshot",
    description="Returns the stored restorable snapshot for one owned resume version.",
    responses={404: {"description": "Resume or version not found for caller."}},
)
def get_version(
    resume_id: str,
    version_id: str,
    session: SessionDep,
    user: CurrentUserDep,
) -> ResumeVersionDetail:
    """Load one version snapshot for an owned resume."""
    return service.get_version(session, user=user, resume_id=resume_id, version_id=version_id)


@router.post(
    "/resumes/{resume_id}/restore/{version_id}",
    response_model=ResumeDataResponse,
    summary="Restore a resume version",
    description=(
        "Restores a snapshot as a new revision and a new version snapshot. "
        "Existing revisions and versions are preserved."
    ),
    responses={
        404: {"description": "Resume or version not found for caller."},
        409: {"description": "Revision conflict: expected_revision_number is stale."},
        422: {"description": "Validation failed for the stored snapshot."},
    },
)
def restore_version(
    resume_id: str,
    version_id: str,
    session: SessionDep,
    settings: SettingsDep,
    user: CurrentUserDep,
    payload: RestoreVersionRequest | None = None,
) -> ResumeDataResponse:
    """Restore a version snapshot as a new revision."""
    return service.restore_version(
        session,
        user=user,
        resume_id=resume_id,
        version_id=version_id,
        payload=payload,
        settings=settings,
    )
