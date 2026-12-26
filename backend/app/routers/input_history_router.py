from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_current_user
from app.database.session import get_db
from app.schemas.resume_builder_schema import (
    InputHistoryCreateRequest,
    InputHistoryListResponse,
    InputHistorySuggestion,
)
from app.services import resume_builder_history as history_service

router = APIRouter(prefix="/input-history", tags=["input-history"])

SessionDep = Annotated[Session, Depends(get_db)]
CurrentUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]


@router.get(
    "/{field_key}",
    response_model=InputHistoryListResponse,
    summary="List recent values for a resume field",
    description=(
        "Returns up to five distinct values the authenticated user recently entered "
        "for an eligible, non-sensitive field, most recently used first."
    ),
    responses={
        401: {"description": "Missing or invalid bearer token."},
        422: {"description": "The field does not support input suggestions."},
    },
)
def get_input_history(
    field_key: str,
    session: SessionDep,
    user: CurrentUserDep,
) -> InputHistoryListResponse:
    """Return recent suggestions for one eligible field."""
    return history_service.list_suggestions(session, user_id=user.id, field_key=field_key)


@router.post(
    "",
    response_model=InputHistorySuggestion,
    status_code=status.HTTP_200_OK,
    summary="Record a field value for suggestions",
    description=(
        "Upserts one value for an eligible field: updates recency and usage count "
        "when reused, and keeps only the most recent values per field."
    ),
    responses={
        401: {"description": "Missing or invalid bearer token."},
        422: {"description": "Field is not eligible or value is invalid."},
    },
)
def save_input_history(
    payload: InputHistoryCreateRequest,
    session: SessionDep,
    user: CurrentUserDep,
) -> InputHistorySuggestion:
    """Record or refresh a suggestion for the authenticated user."""
    return history_service.save_suggestion(session, user_id=user.id, payload=payload)


@router.delete(
    "/{history_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an input suggestion",
    description="Deletes one suggestion owned by the caller.",
    responses={404: {"description": "Suggestion not found or not owned by caller."}},
)
def delete_input_history(
    history_id: str,
    session: SessionDep,
    user: CurrentUserDep,
) -> None:
    """Delete one of the caller's suggestions."""
    history_service.delete_suggestion(session, user_id=user.id, history_id=history_id)
