"""Outil d'ouverture d'applications autorisées (liste blanche stricte)."""

import shutil
import subprocess

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.security import get_allowed_apps


class OpenAppTool(BaseTool):

    @property
    def name(self) -> str:
        return "open_app"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.SENSITIVE

    @property
    def description(self) -> str:
        return (
            "Ouvre une application autorisée depuis la liste blanche d'ATHENA "
            "(ex. vscode, firefox, chromium, calculator, text_editor). "
            "Nécessite validation utilisateur."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "app": {
                    "type": "string",
                    "description": "Nom logique de l'application autorisée.",
                },
            },
            "required": ["app"],
        }

    def execute(self, app: str = "", **kwargs) -> dict:
        if not isinstance(app, str) or not app.strip():
            raise ValueError("Le paramètre app est requis.")

        normalized = app.strip().lower()
        allowed_apps = get_allowed_apps()

        if normalized not in allowed_apps:
            available = ", ".join(sorted(allowed_apps.keys()))
            raise ValueError(
                f"Application non autorisée : {normalized}. "
                f"Applications autorisées : {available}."
            )

        command = list(allowed_apps[normalized])
        executable = shutil.which(command[0])
        if executable is None:
            raise ValueError(
                f"Application introuvable sur le système : {command[0]}."
            )

        command[0] = executable

        process = subprocess.Popen(
            command,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

        return {
            "success": True,
            "app": normalized,
            "pid": process.pid,
        }
