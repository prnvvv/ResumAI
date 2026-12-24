from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_optional_user
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.analysis_schema import (
    EvaluationListResponse,
    EvaluationRequest,
    EvaluationResponse,
)
from app.services import analysis_service

router = APIRouter(prefix="/resumes/{document_id}/analyses", tags=["resume-evaluation"])

SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
OptionalUserDep = Annotated[AuthenticatedUser | None, Depends(get_optional_user)]
GuestTokenDep = Annotated[str | None, Header(alias="X-Guest-Token")]


@router.post(
    "",
    response_model=EvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate an ingested resume",
    description=(
        "Run independent Resume Quality, Job Compatibility and text-based ATS "
        "parseability evaluations. Returns a cached report when the exact same "
        "document and context were already evaluated. Guests need their X-Guest-Token."
    ),
)
def create_evaluation(
    document_id: str,
    session: SessionDep,
    settings: SettingsDep,
    user: OptionalUserDep,
    request: EvaluationRequest | None = None,
    guest_token: GuestTokenDep = None,
) -> EvaluationResponse:
    """Evaluate a completed document and persist the structured report."""
    return analysis_service.evaluate_document(
        session,
        document_id=document_id,
        user=user,
        guest_token=guest_token,
        settings=settings,
        request=request or EvaluationRequest(),
    )


@router.get(
    "/latest",
    response_model=EvaluationResponse,
    summary="Get the latest evaluation for a resume",
)
def get_latest_evaluation(
    document_id: str,
    session: SessionDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> EvaluationResponse:
    """Return the most recent evaluation report for an authorized document."""
    return analysis_service.get_latest_analysis(
        session, document_id=document_id, user=user, guest_token=guest_token
    )


@router.get(
    "",
    response_model=EvaluationListResponse,
    summary="List evaluation history for a resume",
)
def list_evaluations(
    document_id: str,
    session: SessionDep,
    user: OptionalUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    guest_token: GuestTokenDep = None,
) -> EvaluationListResponse:
    """Return evaluation history, newest first, for an authorized document."""
    return analysis_service.list_analyses(
        session,
        document_id=document_id,
        user=user,
        guest_token=guest_token,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{analysis_id}",
    response_model=EvaluationResponse,
    summary="Get one evaluation by id",
)
def get_evaluation(
    document_id: str,
    analysis_id: str,
    session: SessionDep,
    user: OptionalUserDep,
    guest_token: GuestTokenDep = None,
) -> EvaluationResponse:
    """Return a specific evaluation report scoped to its document."""
    return analysis_service.get_analysis(
        session,
        document_id=document_id,
        analysis_id=analysis_id,
        user=user,
        guest_token=guest_token,
    )
