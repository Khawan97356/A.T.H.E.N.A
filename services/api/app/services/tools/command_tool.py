"""Outil de contrôle du PC : exécution de commandes de la liste blanche uniquement."""

import subprocess

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.security import (
    get_allowed_commands,
    get_allowed_dirs,
    get_command_timeout,
    resolve_allowed_path,
)

MAX_OUTPUT_CHARS = 20_000


class RunCommandTool(BaseTool):
    """Exécute une commande nommée de la liste blanche, dans un dossier autorisé."""

    @property
    def name(self) -> str:
        return "run_command"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    @property
    def description(self) -> str:
        return (
            "Exécute une commande de la liste blanche (ATHENA_ALLOWED_COMMANDS) "
            "dans un dossier autorisé, sans shell et avec un délai maximal. "
            "Nécessite validation utilisateur."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "Nom logique de la commande autorisée "
                        "(clé de ATHENA_ALLOWED_COMMANDS)."
                    ),
                },
                "cwd": {
                    "type": "string",
                    "description": (
                        "Dossier de travail, dans les dossiers autorisés "
                        "(optionnel : premier dossier autorisé par défaut)."
                    ),
                },
            },
            "required": ["command"],
        }

    def execute(
        self,
        command: str = "",
        cwd: str = "",
        **kwargs,
    ) -> dict:
        if not isinstance(command, str) or not command.strip():
            raise ValueError("Le paramètre command est requis.")

        allowed_commands = get_allowed_commands()
        key = command.strip().lower()
        argv = allowed_commands.get(key)

        if argv is None:
            raise ValueError(f"Commande non autorisée : {key}.")

        if not isinstance(cwd, str):
            raise ValueError("Le paramètre cwd doit être une chaîne.")

        allowed_dirs = get_allowed_dirs()
        if not allowed_dirs:
            raise ValueError("Aucun dossier autorisé configuré.")

        if cwd.strip():
            workdir = resolve_allowed_path(
                cwd,
                must_exist=True,
                allowed_dirs=allowed_dirs,
            )
            if not workdir.is_dir():
                raise ValueError(
                    "Le dossier de travail n'est pas un dossier."
                )
        else:
            workdir = next(
                (directory for directory in allowed_dirs if directory.is_dir()),
                None,
            )
            if workdir is None:
                raise ValueError("Aucun dossier autorisé existant.")

        timeout = get_command_timeout()

        try:
            completed = subprocess.run(
                argv,
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "command": key,
                "cwd": str(workdir),
                "error": f"Commande interrompue après {timeout} s.",
            }
        except (FileNotFoundError, PermissionError, OSError) as error:
            return {
                "success": False,
                "command": key,
                "cwd": str(workdir),
                "error": f"Commande impossible à lancer : {error}",
            }

        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
        truncated = (
            len(stdout) > MAX_OUTPUT_CHARS or len(stderr) > MAX_OUTPUT_CHARS
        )

        result = {
            "success": completed.returncode == 0,
            "command": key,
            "argv": argv,
            "cwd": str(workdir),
            "returncode": completed.returncode,
            "stdout": stdout[:MAX_OUTPUT_CHARS],
            "stderr": stderr[:MAX_OUTPUT_CHARS],
            "truncated": truncated,
        }

        if completed.returncode != 0:
            result["error"] = f"Code de sortie {completed.returncode}."

        return result
