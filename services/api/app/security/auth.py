"""Authentification locale optionnelle par jeton Bearer (ATHENA_API_TOKEN)."""

import os
import secrets

from dotenv import load_dotenv

from uuid import NAMESPACE_DNS, uuid5

from fastapi import Depends, Header, HTTPException, status

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

load_dotenv()

security=HTTPBearer(auto_error=False)

from app.security.identity import AuthenticatedUser

LOCAL_ADMIN_ID = uuid5(NAMESPACE_DNS, "athena.local.admin")

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> str:
    """Vérifie le jeton d'accès local ATHENA."""

    expected_token = os.getenv("ATHENA_API_TOKEN")

    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Authentification non configurée.",
        )

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not secrets.compare_digest(
        credentials.credentials,
        expected_token,
    ):
        raise HTTPException(
            status_code=401,
            detail="Jeton d'authentification invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return "Khawan"  # Pas de jeton configuré, pas d'authentification requise


def get_configured_api_token() -> str | None:
    """Retourne le jeton configuré via ATHENA_API_TOKEN, ou None si désactivé."""
    token = os.getenv("ATHENA_API_TOKEN", "")
    
    if not token or not token.strip():
        return None
    return token.strip()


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
        raise HTTPException(
            status_code=503,
            detail="Authentification non configurée.",
        )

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

def is_local_admin(user: AuthenticatedUser) -> bool:
        """Vérifie que l'identité correspond à l'administrateur local."""

        return (
            isinstance(user, AuthenticatedUser)
            and user.id == LOCAL_ADMIN_ID
        )
