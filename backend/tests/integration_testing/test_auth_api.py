from __future__ import annotations

from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_optional_user
from app.core.config import get_settings
from tests.conftest import make_resume_pdf, upload_resume

SECRET = "test-supabase-jwt-secret-with-enough-length-123456"


def _token(
    payload: dict[str, Any],
    *,
    secret: str = SECRET,
    algorithm: str = "HS256",
) -> str:
    return jwt.encode(payload, secret, algorithm=algorithm)


@pytest.fixture
def hs256_settings(monkeypatch: pytest.MonkeyPatch, settings: object) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setenv("SUPABASE_URL", "")
    get_settings.cache_clear()


def test_missing_authorization_returns_guest(client: TestClient) -> None:
    assert get_optional_user(None) is None
    response = upload_resume(client, content=make_resume_pdf())
    assert response.status_code == 201
    assert response.json()["guest_access_token"]


def test_malformed_authorization_header_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/resumes", headers={"Authorization": "Basic abc"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_invalid_bearer_token_returns_401_envelope(
    client: TestClient, hs256_settings: None
) -> None:
    response = client.get("/api/v1/resumes", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "unauthorized"
    assert body["error"]["message"] == "Your session is invalid or has expired."
