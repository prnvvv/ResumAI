from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header
from jwt import PyJWKClient

from app.core.config import get_settings
from app.domain.errors import AuthenticationError


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Identity extracted from a verified Supabase access token."""

    id: str
    email: str | None = None


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)


def _decode_token(token: str) -> dict[str, object]:
    settings = get_settings()
    if settings.supabase_jwt_secret:
        try:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Your session is invalid or has expired.") from exc

    if settings.supabase_url:
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        try:
            signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256", "ES256"],
                audience="authenticated",
                options={"verify_aud": False},
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Your session is invalid or has expired.") from exc

    raise AuthenticationError("Authentication is not configured on the server.")


def get_optional_user(
    authorization: Annotated[str | None, Header()] = None,
) -> AuthenticatedUser | None:
    """Return the authenticated user when a valid Bearer token is supplied."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthenticationError("Send a valid Bearer token.")
    claims = _decode_token(token.strip())
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise AuthenticationError("Your session token is missing a subject.")
    email = claims.get("email")
    return AuthenticatedUser(id=subject, email=email if isinstance(email, str) else None)


def get_current_user(
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)],
) -> AuthenticatedUser:
    """Require a verified authenticated user."""
    if user is None:
        raise AuthenticationError("Sign in to continue.")
    return user
