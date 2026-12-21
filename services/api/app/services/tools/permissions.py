"""Gestion des permissions ATHENA."""

from app.services.tools.base import PermissionLevel


class PermissionManager:

    def is_allowed(
        self,
        permission: PermissionLevel,
        approved: bool = False,
    ) -> bool:

        if permission == PermissionLevel.READ:
            return True

        if permission in (
            PermissionLevel.WRITE,
            PermissionLevel.SENSITIVE,
        ):
            return approved is True

        return False