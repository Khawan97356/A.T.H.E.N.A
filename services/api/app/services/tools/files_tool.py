"""Outils de gestion sécurisée des fichiers et documents d'ATHENA."""

from datetime import datetime, timezone
import os
from pathlib import Path
import shutil

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.security import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    get_allowed_dirs,
    get_max_document_bytes,
    is_within_allowed_dirs,
    resolve_allowed_path,
)

MAX_SEARCH_RESULTS = 50
MAX_SCAN_FILES = 2000


def _read_text_with_fallback(path: Path, max_bytes: int) -> tuple[str, bool]:
    """Lit au maximum max_bytes d'un fichier texte (UTF-8 puis latin-1)."""
    with path.open("rb") as handle:
        raw = handle.read(max_bytes + 1)

    truncated = len(raw) > max_bytes
    chunk = raw[:max_bytes]

    try:
        return chunk.decode("utf-8"), truncated
    except UnicodeDecodeError:
        return chunk.decode("latin-1", errors="replace"), truncated


def _read_pdf_text(path: Path, max_bytes: int) -> tuple[str, bool]:
    """Lit un PDF si pypdf est installé."""
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]
    except ImportError as error:
        raise ValueError(
            "La lecture de fichiers PDF nécessite l'installation de 'pypdf'."
        ) from error

    reader = PdfReader(str(path))
    parts: list[str] = []
    total = 0
    truncated = False

    for page in reader.pages:
        text = page.extract_text() or ""
        if total + len(text) > max_bytes:
            parts.append(text[: max(0, max_bytes - total)])
            truncated = True
            break
        parts.append(text)
        total += len(text)

    return "\n".join(parts), truncated


def _display_path(path: Path, allowed_dirs: list[Path]) -> str:
    """Retourne un chemin lisible pour l'utilisateur."""
    for root in allowed_dirs:
        if path == root or path.is_relative_to(root):
            try:
                rel = path.relative_to(root)
                return f"{root.name}/{rel.as_posix()}" if str(rel) != "." else root.name
            except ValueError:
                pass
    return str(path)


class SearchFilesTool(BaseTool):

    @property
    def name(self) -> str:
        return "search_files"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Recherche des fichiers et dossiers par nom (et optionnellement par contenu) "
            "uniquement dans les dossiers autorisés d'ATHENA."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Mot-clé à rechercher dans les noms ou le contenu.",
                },
                "directory": {
                    "type": "string",
                    "description": "Sous-dossier autorisé à parcourir (optionnel).",
                },
                "include_content": {
                    "type": "boolean",
                    "description": "Rechercher aussi dans le texte des documents autorisés.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Nombre maximal de résultats (1 à 50).",
                },
            },
            "required": [],
        }

    def execute(
        self,
        query: str = "",
        directory: str = "",
        include_content: bool = False,
        limit: int = 20,
        **kwargs,
    ) -> dict:
        if not isinstance(query, str):
            raise ValueError("Le paramètre query doit être une chaîne.")
        if not isinstance(directory, str):
            raise ValueError("Le paramètre directory doit être une chaîne.")

        try:
            bounded_limit = max(1, min(int(limit), MAX_SEARCH_RESULTS))
        except (TypeError, ValueError) as error:
            raise ValueError("Le paramètre limit doit être un entier.") from error

        allowed_dirs = get_allowed_dirs()
        roots = (
            [resolve_allowed_path(directory, must_exist=True, allowed_dirs=allowed_dirs)]
            if directory.strip()
            else [d for d in allowed_dirs if d.is_dir()]
        )

        needle = query.strip().lower()
        results: list[dict] = []
        scanned = 0
        max_bytes = get_max_document_bytes()

        for root in roots:
            if not root.is_dir():
                continue

            for current_root, dirnames, filenames in os.walk(root, followlinks=False):
                current_path = Path(current_root)
                # Ignorer les dossiers cachés.
                dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))

                for dirname in dirnames:
                    candidate = (current_path / dirname).resolve(strict=False)
                    if not is_within_allowed_dirs(candidate, allowed_dirs):
                        continue
                    if not needle or needle in dirname.lower():
                        results.append({
                            "path": str(candidate),
                            "display_path": _display_path(candidate, allowed_dirs),
                            "name": dirname,
                            "type": "directory",
                            "match": "name",
                        })
                        if len(results) >= bounded_limit:
                            break
                if len(results) >= bounded_limit:
                    break

                for filename in sorted(filenames):
                    if filename.startswith("."):
                        continue
                    scanned += 1
                    if scanned > MAX_SCAN_FILES:
                        break

                    file_path = current_path / filename
                    if file_path.is_symlink():
                        resolved = file_path.resolve(strict=False)
                        if not is_within_allowed_dirs(resolved, allowed_dirs):
                            continue
                    else:
                        resolved = file_path.resolve(strict=False)

                    match_kind: str | None = None
                    if not needle or needle in filename.lower():
                        match_kind = "name"
                    elif (
                        include_content
                        and resolved.suffix.lower() in ALLOWED_DOCUMENT_EXTENSIONS
                        and resolved.suffix.lower() != ".pdf"
                        and resolved.is_file()
                    ):
                        try:
                            text, _ = _read_text_with_fallback(resolved, min(max_bytes, 100_000))
                            if needle in text.lower():
                                match_kind = "content"
                        except OSError:
                            continue

                    if match_kind is None:
                        continue

                    try:
                        stat = resolved.stat()
                        size_bytes = stat.st_size
                        modified_at = datetime.fromtimestamp(
                            stat.st_mtime, tz=timezone.utc
                        ).isoformat()
                    except OSError:
                        continue

                    results.append({
                        "path": str(resolved),
                        "display_path": _display_path(resolved, allowed_dirs),
                        "name": filename,
                        "type": "file",
                        "size_bytes": size_bytes,
                        "modified_at": modified_at,
                        "match": match_kind,
                    })
                    if len(results) >= bounded_limit:
                        break

                if len(results) >= bounded_limit or scanned > MAX_SCAN_FILES:
                    break
            if len(results) >= bounded_limit or scanned > MAX_SCAN_FILES:
                break

        return {
            "success": True,
            "query": query.strip(),
            "allowed_dirs": [str(d) for d in allowed_dirs],
            "count": len(results),
            "results": results,
        }


class ReadDocumentTool(BaseTool):

    @property
    def name(self) -> str:
        return "read_document"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Lit le contenu d'un document autorisé (.txt, .md, .json, .csv, .pdf, etc.) "
            "situé dans les dossiers autorisés d'ATHENA, avec limite de taille."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Chemin relatif ou absolu du document autorisé.",
                },
            },
            "required": ["path"],
        }

    def execute(self, path: str = "", **kwargs) -> dict:
        allowed_dirs = get_allowed_dirs()
        target = resolve_allowed_path(path, must_exist=True, allowed_dirs=allowed_dirs)

        if not target.is_file():
            raise ValueError("Le chemin demandé n'est pas un fichier.")

        extension = target.suffix.lower()
        if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
            raise ValueError(
                f"Extension non autorisée : {extension or '(aucune)'}."
            )

        max_bytes = get_max_document_bytes()
        if extension == ".pdf":
            content, truncated = _read_pdf_text(target, max_bytes)
        else:
            content, truncated = _read_text_with_fallback(target, max_bytes)

        return {
            "success": True,
            "path": str(target),
            "display_path": _display_path(target, allowed_dirs),
            "extension": extension,
            "size_bytes": target.stat().st_size,
            "truncated": truncated,
            "content": content,
        }


class CreateFolderTool(BaseTool):

    @property
    def name(self) -> str:
        return "create_folder"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    @property
    def description(self) -> str:
        return (
            "Crée un dossier (et ses parents si nécessaire) uniquement "
            "à l'intérieur des dossiers autorisés. Nécessite validation utilisateur."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Chemin du dossier à créer.",
                },
            },
            "required": ["path"],
        }

    def execute(self, path: str = "", **kwargs) -> dict:
        allowed_dirs = get_allowed_dirs()
        target = resolve_allowed_path(path, must_exist=False, allowed_dirs=allowed_dirs)

        if target.exists() and not target.is_dir():
            raise ValueError("Un fichier existe déjà à ce chemin.")

        created = not target.exists()
        target.mkdir(parents=True, exist_ok=True)

        return {
            "success": True,
            "path": str(target),
            "display_path": _display_path(target, allowed_dirs),
            "created": created,
        }


class CreateFileTool(BaseTool):

    @property
    def name(self) -> str:
        return "create_file"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    @property
    def description(self) -> str:
        return (
            "Crée un fichier texte dans les dossiers autorisés (avec création des "
            "dossiers parents si besoin). Nécessite validation utilisateur."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Chemin du fichier à créer.",
                },
                "content": {
                    "type": "string",
                    "description": "Contenu texte à écrire dans le fichier.",
                },
                "overwrite": {
                    "type": "boolean",
                    "description": "Autoriser l'écrasement si le fichier existe déjà.",
                },
            },
            "required": ["path", "content"],
        }

    def execute(
        self,
        path: str = "",
        content: str = "",
        overwrite: bool = False,
        **kwargs,
    ) -> dict:
        if not isinstance(content, str):
            raise ValueError("Le paramètre content doit être une chaîne.")

        encoded = content.encode("utf-8")
        max_bytes = get_max_document_bytes()
        if len(encoded) > max_bytes:
            raise ValueError(
                f"Contenu trop volumineux ({len(encoded)} > {max_bytes} octets)."
            )

        allowed_dirs = get_allowed_dirs()
        target = resolve_allowed_path(path, must_exist=False, allowed_dirs=allowed_dirs)

        if target.exists() and target.is_dir():
            raise ValueError("Un dossier existe déjà à ce chemin.")

        if target.exists() and not overwrite:
            raise ValueError(
                "Le fichier existe déjà. Utilise overwrite=true pour le remplacer."
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encoded)

        return {
            "success": True,
            "path": str(target),
            "display_path": _display_path(target, allowed_dirs),
            "size_bytes": len(encoded),
            "overwritten": bool(overwrite),
        }


class OrganizeFilesTool(BaseTool):

    @property
    def name(self) -> str:
        return "organize_files"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    @property
    def description(self) -> str:
        return (
            "Organise des fichiers via un plan d'opérations (mkdir, move, rename) "
            "dans les dossiers autorisés. Supporte dry_run=true pour prévisualiser "
            "et nécessite validation utilisateur pour exécuter."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "operations": {
                    "type": "array",
                    "description": (
                        "Liste d'opérations : {action: 'mkdir'|'move'|'rename', "
                        "source?: string, destination: string, overwrite?: boolean}."
                    ),
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "Si true, simule et retourne le plan sans rien modifier.",
                },
            },
            "required": ["operations"],
        }

    def execute(
        self,
        operations: list[dict] | None = None,
        dry_run: bool = False,
        **kwargs,
    ) -> dict:
        if not isinstance(operations, list) or not operations:
            raise ValueError("Le paramètre operations doit être une liste non vide.")

        if len(operations) > 100:
            raise ValueError("Trop d'opérations (maximum 100).")

        allowed_dirs = get_allowed_dirs()
        validated: list[dict] = []

        for index, op in enumerate(operations):
            if not isinstance(op, dict):
                raise ValueError(f"Opération #{index + 1} invalide.")

            action = str(op.get("action", "")).strip().lower()
            overwrite = bool(op.get("overwrite", False))

            if action == "mkdir":
                dest = resolve_allowed_path(
                    op.get("destination", ""),
                    must_exist=False,
                    allowed_dirs=allowed_dirs,
                )
                validated.append({
                    "action": "mkdir",
                    "destination": str(dest),
                    "display_destination": _display_path(dest, allowed_dirs),
                    "overwrite": False,
                })
            elif action in ("move", "rename"):
                src = resolve_allowed_path(
                    op.get("source", ""),
                    must_exist=True,
                    allowed_dirs=allowed_dirs,
                )
                dest = resolve_allowed_path(
                    op.get("destination", ""),
                    must_exist=False,
                    allowed_dirs=allowed_dirs,
                )
                if dest.exists() and not overwrite:
                    raise ValueError(
                        f"Destination déjà existante : {_display_path(dest, allowed_dirs)}"
                    )
                if src == dest:
                    raise ValueError("La source et la destination sont identiques.")
                if src.is_dir() and dest.is_relative_to(src):
                    raise ValueError(
                        "Impossible de déplacer un dossier à l'intérieur de lui-même."
                    )
                validated.append({
                    "action": action,
                    "source": str(src),
                    "display_source": _display_path(src, allowed_dirs),
                    "destination": str(dest),
                    "display_destination": _display_path(dest, allowed_dirs),
                    "overwrite": overwrite,
                })
            else:
                raise ValueError(
                    f"Action non supportée à l'opération #{index + 1} : {action}."
                )

        if dry_run:
            return {
                "success": True,
                "dry_run": True,
                "planned_count": len(validated),
                "plan": validated,
            }

        applied: list[dict] = []
        for item in validated:
            dest = Path(item["destination"])
            if item["action"] == "mkdir":
                dest.mkdir(parents=True, exist_ok=True)
                applied.append({
                    "action": "mkdir",
                    "destination": item["display_destination"],
                    "status": "done",
                })
            else:
                src = Path(item["source"])
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() and item["overwrite"]:
                    if dest.is_dir():
                        shutil.rmtree(dest)
                    else:
                        dest.unlink()
                shutil.move(str(src), str(dest))
                applied.append({
                    "action": item["action"],
                    "source": item["display_source"],
                    "destination": item["display_destination"],
                    "status": "done",
                })

        return {
            "success": True,
            "dry_run": False,
            "applied_count": len(applied),
            "applied": applied,
        }
