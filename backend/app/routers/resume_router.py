from __future__ import annotations

import contextlib
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.domain.errors import NotFoundError, ValidationRequestError
from app.schemas.resume_schema import (
    IngestionStatusResponse,
    JobContext,
    ResumeIngestionResponse,
    ResumeListResponse,
)
from app.services import resume_service as service
from app.services.resume_mapper import build_response

router = APIRouter(prefix="/resumes", tags=["resume-ingestion"])

SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
OptionalUserDep = Annotated[AuthenticatedUser | None, Depends(get_optional_user)]
CurrentUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]
GuestTokenDep = Annotated[str | None, Header(alias="X-Guest-Token")]


def _job_context_from_form(
    *,
    job_description: str | None,
    target_role: str | None,
    company_name: str | None,
    experience_level: str | None,
    additional_context: str | None,
) -> JobContext:
    try:
        return JobContext(
            job_description=job_description,
            target_role=target_role,
            company_name=company_name,
            experience_level=experience_level,
            additional_context=additional_context,
        )
    except ValidationError as exc:
        fields = {
            ".".join(str(part) for part in error["loc"]): error["msg"] for error in exc.errors()
        }
        raise ValidationRequestError(
            "One or more job information fields are invalid.",
            details={"fields": fields},
        ) from exc


@router.post(
    "/upload",
    response_model=ResumeIngestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a resume",
    description=(
        "Upload one PDF or DOCX resume (max 10 MB) with optional job context. "
        "Guests may upload without signing in and receive a one-time X-Guest-Token; "
        "authenticated Supabase users receive persistent history and checksum deduplication."
    ),
)
def upload_resume(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    user: OptionalUserDep,
    file: Annotated[
        UploadFile, File(description="PDF or DOCX resume file (single file, max 10 MB)")
    ],
    job_description: Annotated[str | None, Form()] = None,
    target_role: Annotated[str | None, Form()] = None,
    company_name: Annotated[str | None, Form()] = None,
    experience_level: Annotated[str | None, Form()] = None,
    additional_context: Annotated[str | None, Form()] = None,
) -> ResumeIngestionResponse:
    """Validate, store, parse, normalize, and return a resume document."""
    content_length = request.headers.get("content-length")
    # Allow modest multipart/form-field overhead above the file limit.
    if (
        content_length
        and content_length.isdigit()
        and int(content_length) > settings.max_upload_bytes + (256 * 1024)
    ):
        from app.domain.errors import FileTooLargeError

        raise FileTooLargeError(details={"max_bytes": settings.max_upload_bytes})

    context = _job_context_from_form(
        job_description=job_description,
        target_role=target_role,
        company_name=company_name,
        experience_level=experience_level,
        additional_context=additional_context,
    )
    try:
        outcome = service.ingest_upload(
            session,
            upload_file=file,
            filename=file.filename,
            content_type=file.content_type,
            job_context=context,
            user=user,
            settings=settings,
        )
    finally:
        with contextlib.suppress(Exception):
            file.file.close()

    document = outcome.document
    return build_response(
        document, guest_access_token=outcome.guest_access_token, deduplicated=outcome.deduplicated
    )


@router.get(
    "",
    response_model=ResumeListResponse,
    summary="List previously uploaded resumes",
    description="Authenticated users only. Returns documents owned by the caller, newest first.",
)
def list_resumes(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ResumeListResponse:
    """List the authenticated user's previous uploads."""
    return service.list_resumes(session, user=user, limit=limit, offset=offset)


@router.get(
    "/{document_id}/status",
    response_model=IngestionStatusResponse,
    summary="Get resume ingestion status",
    description="Returns the current lifecycle status and stage for the document owner or guest token holder.",
)
def get_ingestion_status(
    document_id: str,
    session: SessionDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> IngestionStatusResponse:
    """Return processing status for one document."""
    return service.get_status(session, document_id=document_id, user=user, guest_token=guest_token)


@router.get(
    "/{document_id}/preview",
    summary="Stream the original resume for preview",
    response_class=FileResponse,
    responses={
        200: {
            "content": {"application/pdf": {}, "application/octet-stream": {}},
            "description": "Authorized document stream (inline PDF or DOCX).",
        },
        404: {"description": "Document not found or not owned by caller."},
    },
)
def preview_resume(
    document_id: str,
    session: SessionDep,
    settings: SettingsDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> FileResponse:
    """Stream the stored original file; storage paths are never exposed."""
    try:
        preview = service.get_preview_file(
            session,
            document_id=document_id,
            user=user,
            guest_token=guest_token,
            settings=settings,
        )
    except NotFoundError:
        raise
    return FileResponse(
        path=preview.path,
        media_type=preview.mime_type,
        filename=preview.filename,
        content_disposition_type="inline",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.get(
    "/{document_id}",
    response_model=ResumeIngestionResponse,
    summary="Get parsed resume",
    description="Returns the standardized extraction for a completed document. Requires owner auth or guest token.",
    responses={
        404: {"description": "Document not found or not owned by caller."},
        409: {"description": "Document is still processing."},
        422: {"description": "Document processing failed."},
    },
)
def get_parsed_resume(
    document_id: str,
    session: SessionDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> ResumeIngestionResponse:
    """Return the normalized extraction for an authorized document."""
    return service.get_parsed_resume(
        session, document_id=document_id, user=user, guest_token=guest_token
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an uploaded resume",
    description="Deletes the database record and private stored file after ownership checks.",
    responses={404: {"description": "Document not found or not owned by caller."}},
)
def delete_resume(
    document_id: str,
    session: SessionDep,
    settings: SettingsDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> None:
    """Delete an authorized document and clean up its stored file."""
    service.delete_resume(
        session,
        document_id=document_id,
        user=user,
        guest_token=guest_token,
        settings=settings,
    )
