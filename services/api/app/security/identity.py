"""Identité authentifiée des utilisateurs ATHENA."""

from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    username: str


def require_authenticated_user(
    user: AuthenticatedUser | None,
) -> AuthenticatedUser:
    """Refuse toute action sans identité vérifiée."""

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
        )

    return user