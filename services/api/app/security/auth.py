"""Authentification locale optionnelle par jeton Bearer (ATHENA_API_TOKEN)."""

import os
import secrets
from uuid import NAMESPACE_DNS, uuid5

from fastapi import Header, HTTPException, status

from app.security.identity import AuthenticatedUser

LOCAL_ADMIN_ID = uuid5(NAMESPACE_DNS, "athena.local.admin")


def get_configured_api_token() -> str | None:
    """Retourne le jeton configuré via ATHENA_API_TOKEN, ou None si désactivé."""
    token = os.getenv("ATHENA_API_TOKEN", "").strip()
    return token or None


def is_auth_enabled() -> bool:
    """Indique si la protection par jeton Bearer est active."""
    return get_configured_api_token() is not None


def require_api_auth(
    authorization: str | None = Header(default=None),
) -> AuthenticatedUser | None:
    """
    Protège les endpoints lorsque ATHENA_API_TOKEN est défini.

    - Variable absente/vide : mode local sans authentification (retourne None).
    - Variable définie : exige `Authorization: Bearer <token>` vérifié en temps constant.
    """
    expected = get_configured_api_token()
    if expected is None:
        return None

    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    scheme, _, provided = authorization.partition(" ")
    if (
        scheme.lower() != "bearer"
        or not provided.strip()
        or not secrets.compare_digest(provided.strip(), expected)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton d'authentification invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(id=LOCAL_ADMIN_ID, username="local_admin")
