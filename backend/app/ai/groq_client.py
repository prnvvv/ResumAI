from __future__ import annotations

import json
import logging
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.domain.analysis_errors import AiProviderError, AiResponseError
from app.schemas.analysis_schema import UsageInfo

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504})


class GroqClient:
    """Centralized server-side Groq REST client with strict structured output validation."""

    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None) -> None:
        self._settings = settings
        self._api_key = settings.groq_api_key
        self._base_url = settings.groq_base_url.rstrip("/")
        self._model = settings.groq_model
        self._timeout = settings.groq_timeout_seconds
        self._max_retries = max(0, settings.groq_max_retries)
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=transport,
        )

    @property
    def available(self) -> bool:
        return bool(self._api_key)

    @property
    def model(self) -> str:
        return self._model

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> GroqClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def complete_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        call_count: int = 1,
    ) -> tuple[T, UsageInfo]:
        """Call Groq chat completions in JSON mode and validate the parsed response."""
        if not self._api_key:
            raise AiProviderError("Groq API key is not configured.")
        if call_count < 1:
            raise ValueError("call_count must be at least 1")

        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
            "max_tokens": 4096,
            "stream": False,
        }

        started = time.perf_counter()
        api_calls = 0
        last_error: Exception | None = None
        data: dict[str, object] | None = None

        for attempt in range(self._max_retries + 1):
            api_calls += 1
            try:
                response = self._client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException as exc:
                last_error = exc
                logger.warning("groq.request_timeout attempt=%s model=%s", attempt + 1, self._model)
                if attempt < self._max_retries:
                    time.sleep(0.3 * (2**attempt))
                    continue
                raise AiProviderError() from exc
            except httpx.HTTPError as exc:
                logger.warning("groq.request_error attempt=%s", attempt + 1)
                raise AiProviderError() from exc

            if response.status_code in _RETRYABLE_STATUS:
                last_error = RuntimeError(f"Groq returned HTTP {response.status_code}")
                retry_after = response.headers.get("retry-after")
                delay = (
                    min(float(retry_after), 5.0)
                    if retry_after and retry_after.replace(".", "", 1).isdigit()
                    else 0.3 * (2**attempt)
                )
                logger.warning(
                    "groq.retryable_status status=%s attempt=%s",
                    response.status_code,
                    attempt + 1,
                )
                if attempt < self._max_retries:
                    time.sleep(delay)
                    continue
                raise AiProviderError() from last_error
            if response.status_code >= 400:
                logger.warning("groq.http_error status=%s", response.status_code)
                raise AiProviderError()

            try:
                body: object = response.json()
            except ValueError as exc:
                raise AiResponseError() from exc
            if not isinstance(body, dict):
                raise AiResponseError()
            choices = body.get("choices")
            if not isinstance(choices, list) or not choices:
                raise AiResponseError()
            first = choices[0]
            if not isinstance(first, dict):
                raise AiResponseError()
            message = first.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise AiResponseError()
            try:
                parsed: object = json.loads(content)
            except ValueError as exc:
                raise AiResponseError() from exc
            if not isinstance(parsed, dict):
                raise AiResponseError()
            data = parsed
            usage_payload = body.get("usage")
            usage_dict = usage_payload if isinstance(usage_payload, dict) else {}
            latency_ms = max(int((time.perf_counter() - started) * 1000), 0)
            usage = UsageInfo(
                api_calls=api_calls * call_count,
                prompt_tokens=usage_dict.get("prompt_tokens"),
                completion_tokens=usage_dict.get("completion_tokens"),
                total_tokens=usage_dict.get("total_tokens"),
                model=self._model,
                latency_ms=latency_ms,
            )
            logger.info(
                "groq.completed model=%s api_calls=%s latency_ms=%s",
                self._model,
                usage.api_calls,
                latency_ms,
            )
            try:
                return response_model.model_validate(data), usage
            except ValidationError as exc:
                logger.warning("groq.schema_validation_failed model=%s", self._model)
                raise AiResponseError() from exc

        raise AiProviderError() from last_error
