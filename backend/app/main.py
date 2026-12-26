from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.database.session import get_session_factory, init_database
from app.domain.errors import AppError, error_payload
from app.routers.analysis_router import router as analysis_router
from app.routers.health_router import router as health_router
from app.routers.input_history_router import router as input_history_router
from app.routers.resume_builder_router import router as resume_builder_router
from app.routers.resume_router import router as resume_router
from app.services import resume_service

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = get_settings()
    configure_logging(settings.log_level)
    init_database(settings)
    # Opportunistic guest cleanup at boot; uploads also purge expired guests.
    try:
        session = get_session_factory()()
        try:
            storage = resume_service.get_storage(settings)
            resume_service.cleanup_expired_guests(session, storage)
        finally:
            session.close()
    except Exception:
        logger.exception("startup.guest_cleanup_failed")
    yield


def create_app() -> FastAPI:
    """Create and configure the ResumAI FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "ResumAI backend API. The resume ingestion module validates, stores, parses, "
            "and normalizes PDF/DOCX resumes into a documented extraction contract for "
            "independent AI analysis and ATS scoring modules."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Guest-Token"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        incoming = request.headers.get("X-Request-ID")
        request.state.request_id = (
            incoming if incoming and len(incoming) <= 128 else uuid.uuid4().hex
        )
        is_ingestion_api = request.url.path.startswith("/api/v1/resumes")
        started = time.perf_counter()
        if is_ingestion_api:
            logger.info(
                "api.request_started method=%s path=%s request_id=%s",
                request.method,
                request.url.path,
                request.state.request_id,
            )
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        if is_ingestion_api:
            logger.info(
                "api.request_completed method=%s path=%s status_code=%s duration_ms=%s "
                "request_id=%s",
                request.method,
                request.url.path,
                response.status_code,
                int((time.perf_counter() - started) * 1000),
                request.state.request_id,
            )
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error(
                "api.app_error status_code=%s code=%s request_id=%s",
                exc.status_code,
                exc.code,
                _request_id(request),
            )
        else:
            logger.info(
                "api.client_error status_code=%s code=%s request_id=%s",
                exc.status_code,
                exc.code,
                _request_id(request),
            )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                request_id=_request_id(request),
            ),
            headers={"X-Request-ID": _request_id(request)},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        fields = {
            ".".join(str(part) for part in error.get("loc", [])): error.get("msg", "Invalid value")
            for error in exc.errors()
        }
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_payload(
                code="validation_error",
                message="Check the request fields and try again.",
                details={"fields": fields},
                request_id=_request_id(request),
            ),
            headers={"X-Request-ID": _request_id(request)},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        code = "http_error" if exc.status_code < 500 else "internal_error"
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(
                code=code,
                message=message if exc.status_code < 500 else "Something went wrong.",
                request_id=_request_id(request),
            ),
            headers={"X-Request-ID": _request_id(request)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("api.unhandled_error", extra={"request_id": _request_id(request)})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload(
                code="internal_error",
                message="Something went wrong. Please try again.",
                request_id=_request_id(request),
            ),
            headers={"X-Request-ID": _request_id(request)},
        )

    app.include_router(health_router)
    app.include_router(resume_router, prefix=settings.api_v1_prefix)
    app.include_router(resume_builder_router, prefix=settings.api_v1_prefix)
    app.include_router(input_history_router, prefix=settings.api_v1_prefix)
    app.include_router(analysis_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
