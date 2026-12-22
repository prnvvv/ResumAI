from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest

from app.core.auth import _decode_token, get_optional_user
from app.core.config import get_settings
from app.domain.errors import AuthenticationError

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


def test_valid_hs256_token_is_decoded(hs256_settings: None) -> None:
    token = _token(
        {
            "sub": "user-123",
            "email": "ada@example.com",
            "aud": "authenticated",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        }
    )
    claims = _decode_token(token)
    assert claims["sub"] == "user-123"
    assert claims["email"] == "ada@example.com"


def test_expired_token_is_rejected(hs256_settings: None) -> None:
    token = _token(
        {
            "sub": "user-123",
            "aud": "authenticated",
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        }
    )
    with pytest.raises(AuthenticationError):
        _decode_token(token)


def test_wrong_secret_is_rejected(hs256_settings: None) -> None:
    token = _token(
        {
            "sub": "user-123",
            "aud": "authenticated",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        secret="a-different-secret-with-enough-length-1234567890",
    )
    with pytest.raises(AuthenticationError):
        _decode_token(token)


def test_wrong_audience_is_rejected(hs256_settings: None) -> None:
    token = _token(
        {
            "sub": "user-123",
            "aud": "anon",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        }
    )
    with pytest.raises(AuthenticationError):
        _decode_token(token)


def test_missing_subject_is_rejected(hs256_settings: None) -> None:
    token = _token(
        {
            "email": "ada@example.com",
            "aud": "authenticated",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        }
    )
    with pytest.raises(AuthenticationError):
        get_optional_user(f"Bearer {token}")
