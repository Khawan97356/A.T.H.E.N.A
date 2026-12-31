"""Détection non destructive de dérive documentaire pour le Knowledge Engine."""

from dataclasses import dataclass

from app.services.knowledge.document_fetcher import (
    calculate_document_hash,
    fetch_local_document,
    verify_document_excerpt,
)


@dataclass(frozen=True)
class DriftReport:
    """Résultat de la vérification d'un document local par rapport à une preuve."""

    file_path: str
    recorded_sha256: str | None
    current_sha256: str
    has_drifted: bool
    excerpt_present: bool | None


def detect_document_drift(
    file_path: str,
    *,
    allowed_directory: str,
    recorded_sha256: str | None = None,
    excerpt: str | None = None,
) -> DriftReport:
    """Relit un document local autorisé et détecte s'il a changé depuis l'enregistrement.

    Ne modifie ni le document ni la base de données.
    """

    document = fetch_local_document(
        file_path,
        allowed_directory=allowed_directory,
    )
    current_sha256 = calculate_document_hash(document.content)
    has_drifted = (
        recorded_sha256 is not None and current_sha256 != recorded_sha256
    )

    excerpt_present: bool | None = None
    if excerpt is not None:
        excerpt_present = verify_document_excerpt(document, excerpt)

    return DriftReport(
        file_path=document.path,
        recorded_sha256=recorded_sha256,
        current_sha256=current_sha256,
        has_drifted=has_drifted,
        excerpt_present=excerpt_present,
    )
