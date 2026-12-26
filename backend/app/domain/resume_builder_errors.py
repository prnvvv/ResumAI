from __future__ import annotations

from app.domain.errors import AppError


class ResumeNotFoundError(AppError):
    """Raised when a resume does not exist or is not owned by the caller."""

    code = "resume_not_found"
    message = "Resume was not found."
    status_code = 404


class VersionNotFoundError(AppError):
    """Raised when a resume version does not exist for an owned resume."""

    code = "version_not_found"
    message = "Resume version was not found."
    status_code = 404


class InputHistoryNotFoundError(AppError):
    """Raised when an input history suggestion does not belong to the caller."""

    code = "input_history_not_found"
    message = "Input suggestion was not found."
    status_code = 404


class RevisionConflictError(AppError):
    """Raised when an update targets an outdated revision of a resume."""

    code = "revision_conflict"
    message = "This resume was changed in another session. Reload the latest version and try again."
    status_code = 409


class ResumePersistenceError(AppError):
    """Raised when a resume database operation fails."""

    code = "database_error"
    message = "The resume could not be saved. Please try again."
    status_code = 503
