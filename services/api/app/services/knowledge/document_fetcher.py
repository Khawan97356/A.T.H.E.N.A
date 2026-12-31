"""Lecture sécurisée des documents locaux du Knowledge Engine ATHENA.

Première version :
- Documents texte locaux uniquement.
- Aucun accès Internet.
- Aucune modification des fichiers.
- Lecture limitée aux répertoires autorisés.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path


MAX_DOCUMENT_SIZE = 1_000_000

ALLOWED_EXTENSIONS = frozenset({
    ".txt",
    ".md",
})


@dataclass(frozen=True)
class FetchedDocument:
    """Document récupéré depuis une source locale."""

    path: str
    content: str
    size: int


def fetch_local_document(
    file_path: str,
    *,
    allowed_directory: str,
) -> FetchedDocument:
    """Lit un document local autorisé sans le modifier."""

    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("Le chemin du document est obligatoire.")

    if not isinstance(allowed_directory, str) or not allowed_directory.strip():
        raise ValueError("Le répertoire autorisé est obligatoire.")

    allowed_root = Path(allowed_directory).resolve(strict=True)
    requested_path = Path(file_path).resolve(strict=True)

    if not allowed_root.is_dir():
        raise ValueError("Le répertoire autorisé est invalide.")

    if not requested_path.is_relative_to(allowed_root):
        raise PermissionError(
            "Le document est en dehors du répertoire autorisé."
        )

    if not requested_path.is_file():
        raise ValueError("La source doit être un fichier.")

    if requested_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Extension de fichier non autorisée.")

    size = requested_path.stat().st_size

    if size > MAX_DOCUMENT_SIZE:
        raise ValueError("Document trop volumineux.")

    content = requested_path.read_text(encoding="utf-8")

    return FetchedDocument(
        path=str(requested_path),
        content=content,
        size=size,
    )

def calculate_document_hash(content: str) -> str:
    """Retourne l'empreinte SHA-256 du contenu d'un document."""

    return hashlib.sha256(content.encode("utf-8")).hexdigest() 

def _normalize_text(text: str) -> str:
    """Ignore la casse et les différences d'espacement."""

    return " ".join(text.split()).casefold()


def verify_document_excerpt(
    document: FetchedDocument,
    excerpt: str,
) -> bool:
    """Vérifie qu'un extrait figure dans le document."""

    normalized_excerpt = _normalize_text(excerpt)

    if not normalized_excerpt:
        return False

    return normalized_excerpt in _normalize_text(document.content)
