from __future__ import annotations

from app.domain.errors import AppError


class EvaluationUnavailableError(AppError):
    code = "evaluation_unavailable"
    message = "The evaluation service is temporarily unavailable. Try again shortly."
    status_code = 503


class AiProviderError(AppError):
    code = "ai_provider_error"
    message = "The AI provider could not complete the evaluation. Try again shortly."
    status_code = 503


class AiResponseError(AppError):
    code = "ai_response_error"
    message = "The AI provider returned an invalid response."
    status_code = 502


class InsufficientInputError(AppError):
    code = "insufficient_input"
    message = "The resume contains too little extractable text to evaluate."
    status_code = 422
