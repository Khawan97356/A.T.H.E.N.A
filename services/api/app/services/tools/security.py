"""Politiques de sécurité des outils locaux d'ATHENA (chemins et applications)."""

import json
import os
from pathlib import Path

# security.py -> tools -> services -> app -> api -> services -> racine du dépôt
REPO_ROOT = Path(__file__).resolve().parents[5]

ALLOWED_DOCUMENT_EXTENSIONS = frozenset({
    ".txt",
    ".md",
    ".markdown",
    ".json",
    ".csv",
    ".log",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".html",
    ".css",
    ".sql",
    ".pdf",
})

DEFAULT_ALLOWED_APPS: dict[str, list[str]] = {
    "vscode": ["code"],
    "firefox": ["firefox"],
    "chromium": ["chromium"],
    "calculator": ["gnome-calculator"],
    "text_editor": ["gnome-text-editor"],
}

# Aucune commande n'est autorisée par défaut : l'utilisateur doit définir
# ATHENA_ALLOWED_COMMANDS (objet JSON nom logique -> commande ou liste d'arguments).
DEFAULT_ALLOWED_COMMANDS: dict[str, list[str]] = {}


def get_max_document_bytes() -> int:
    """Taille maximale lue ou écrite pour un document (octets)."""
    raw = os.getenv("ATHENA_MAX_DOCUMENT_BYTES", "200000")
    try:
        value = int(raw)
    except ValueError:
        return 200_000
    return max(1024, min(value, 5_000_000))


def get_allowed_dirs() -> list[Path]:
    """Retourne les dossiers canoniques autorisés pour les outils fichiers."""
    configured = os.getenv("ATHENA_ALLOWED_DIRS", "").strip()

    if configured:
        raw_entries = [
            entry.strip()
            for entry in configured.split(os.pathsep)
            if entry.strip()
        ]
        dirs = [Path(entry).expanduser().resolve(strict=False) for entry in raw_entries]
    else:
        dirs = [
            (REPO_ROOT / "docs").resolve(strict=False),
            (REPO_ROOT / "workspace").resolve(strict=False),
        ]

    # Dédupliquer tout en conservant l'ordre.
    unique: list[Path] = []
    for directory in dirs:
        if directory not in unique:
            unique.append(directory)
    return unique


def is_within_allowed_dirs(path: Path, allowed_dirs: list[Path] | None = None) -> bool:
    """Vérifie qu'un chemin canonique appartient à l'un des dossiers autorisés."""
    roots = allowed_dirs if allowed_dirs is not None else get_allowed_dirs()
    resolved = path.resolve(strict=False)
    return any(resolved == root or resolved.is_relative_to(root) for root in roots)


def resolve_allowed_path(
    raw_path: str,
    *,
    must_exist: bool = False,
    allowed_dirs: list[Path] | None = None,
) -> Path:
    """
    Résout un chemin utilisateur et refuse toute sortie des dossiers autorisés
    (path traversal ../, chemins absolus hors liste blanche, liens symboliques externes).
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("Le chemin est requis.")

    if "\x00" in raw_path:
        raise ValueError("Chemin invalide.")

    roots = allowed_dirs if allowed_dirs is not None else get_allowed_dirs()
    if not roots:
        raise ValueError("Aucun dossier autorisé configuré.")

    candidate = Path(raw_path.strip()).expanduser()
    if not candidate.is_absolute():
        # Pour un chemin relatif, on le rattache au premier dossier autorisé.
        candidate = roots[0] / candidate

    # Refuser si le chemin ou l'un de ses parents résolus sort des dossiers autorisés.
    resolved = candidate.resolve(strict=False)

    if not is_within_allowed_dirs(resolved, roots):
        raise ValueError("Accès refusé : chemin hors des dossiers autorisés.")

    if must_exist and not resolved.exists():
        raise ValueError(f"Chemin introuvable : {raw_path}")

    return resolved


def get_command_timeout() -> int:
    """Délai maximal d'une commande autorisée (secondes, 1 à 60)."""

    raw = os.getenv("ATHENA_COMMAND_TIMEOUT", "10")
    try:
        value = int(raw)
    except ValueError:
        return 10
    return max(1, min(value, 60))


def get_allowed_commands() -> dict[str, list[str]]:
    """
    Retourne la liste blanche des commandes autorisées (nom logique -> argv).
    Configurable via ATHENA_ALLOWED_COMMANDS au format JSON.
    """

    raw = os.getenv("ATHENA_ALLOWED_COMMANDS", "").strip()
    if not raw:
        return dict(DEFAULT_ALLOWED_COMMANDS)

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(
            "ATHENA_ALLOWED_COMMANDS doit être un objet JSON valide."
        ) from error

    if not isinstance(parsed, dict):
        raise ValueError("ATHENA_ALLOWED_COMMANDS doit être un objet JSON.")

    commands: dict[str, list[str]] = {}
    for name, command in parsed.items():
        if not isinstance(name, str) or not name.strip():
            continue
        if isinstance(command, str) and command.strip():
            # Une chaîne simple est découpée en un seul exécutable (sans args).
            commands[name.strip().lower()] = [command.strip()]
        elif (
            isinstance(command, list)
            and command
            and all(isinstance(part, str) and part.strip() for part in command)
        ):
            commands[name.strip().lower()] = [part.strip() for part in command]

    return commands


def get_allowed_apps() -> dict[str, list[str]]:
    """
    Retourne la liste blanche des applications autorisées (nom logique -> commande).
    Configurable via ATHENA_ALLOWED_APPS au format JSON.
    """
    raw = os.getenv("ATHENA_ALLOWED_APPS", "").strip()
    if not raw:
        return dict(DEFAULT_ALLOWED_APPS)

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(
            "ATHENA_ALLOWED_APPS doit être un objet JSON valide."
        ) from error

    if not isinstance(parsed, dict):
        raise ValueError("ATHENA_ALLOWED_APPS doit être un objet JSON.")

    apps: dict[str, list[str]] = {}
    for name, command in parsed.items():
        if not isinstance(name, str) or not name.strip():
            continue
        if isinstance(command, str) and command.strip():
            apps[name.strip().lower()] = [command.strip()]
        elif (
            isinstance(command, list)
            and command
            and all(isinstance(part, str) and part.strip() for part in command)
        ):
            apps[name.strip().lower()] = [part.strip() for part in command]

    return apps
