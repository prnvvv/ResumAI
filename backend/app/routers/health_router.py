from __future__ import annotations

import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.database.session import get_session_factory

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/healthz", summary="Liveness probe")
def healthz() -> dict[str, str]:
    """Return ok while the process is running."""
    return {"status": "ok"}


@router.get("/readyz", summary="Readiness probe")
def readyz() -> dict[str, str]:
    """Return ready after a database round trip succeeds."""
    try:
        session = get_session_factory()()
        try:
            session.execute(text("SELECT 1"))
        finally:
            session.close()
    except Exception:
        logger.exception("health.readiness_failed")
        return {"status": "degraded"}
    return {"status": "ready"}
