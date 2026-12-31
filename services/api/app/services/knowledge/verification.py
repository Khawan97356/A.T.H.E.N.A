"""Vérification déterministe des connaissances ATHENA.

Ce module évalue les preuves déclarées.
Il ne consulte pas Internet et ne certifie pas la vérité d'une affirmation.
"""

from dataclasses import dataclass
from enum import Enum
from urllib.parse import urlparse

from app.services.knowledge.sources import KnowledgeSource


class VerificationStatus(str, Enum):
    INSUFFICIENT = "insufficient"
    SUPPORTED = "supported"
    CONFLICTED = "conflicted"


@dataclass(frozen=True)
class Evidence:
    """Preuve associée à une affirmation."""

    source: KnowledgeSource
    supports_claim: bool
    excerpt: str


@dataclass(frozen=True)
class VerificationResult:
    """Résultat d'une évaluation de preuves."""

    claim: str
    status: VerificationStatus
    supporting_sources: int
    contradicting_sources: int
    explanation: str


def _source_identity(source: KnowledgeSource) -> str:
    """Identifie une source sans confondre URL et indépendance éditoriale."""

    parsed = urlparse(source.url)

    return (
        parsed.scheme.lower()
        + "://"
        + (parsed.hostname or "").lower()
        + (parsed.path.rstrip("/") or "/")
    )


def verify_knowledge(
    claim: str,
    evidences: list[Evidence],
    *,
    min_sources: int = 2,
) -> VerificationResult:
    """Évalue les preuves fournies sans modifier les données.

    Plusieurs URL distinctes ne garantissent pas des sources indépendantes.
    Le statut SUPPORTED signifie seulement que les preuves déclarées
    satisfont les critères de cette première version.
    """

    if not isinstance(claim, str) or not claim.strip():
        raise ValueError("L'affirmation ne peut pas être vide.")

    if not isinstance(min_sources, int) or isinstance(min_sources, bool):
        raise ValueError("min_sources doit être un entier positif.")

    if min_sources < 1:
        raise ValueError("min_sources doit être supérieur ou égal à 1.")

    if not isinstance(evidences, list):
        raise TypeError("evidences doit être une liste.")

    supporting = set()
    contradicting = set()

    for evidence in evidences:
        if not isinstance(evidence, Evidence):
            raise TypeError("Chaque preuve doit être un objet Evidence.")

        if not isinstance(evidence.source, KnowledgeSource):
            raise TypeError("La source doit être un objet KnowledgeSource.")

        if not isinstance(evidence.supports_claim, bool):
            raise TypeError("supports_claim doit être un booléen.")

        if not isinstance(evidence.excerpt, str) or not evidence.excerpt.strip():
            continue

        identity = _source_identity(evidence.source)

        if evidence.supports_claim:
            supporting.add(identity)
        else:
            contradicting.add(identity)

    if contradicting:
        status = VerificationStatus.CONFLICTED
        explanation = (
            "Des preuves contradictoires ont été déclarées. "
            "Une vérification supplémentaire est nécessaire."
        )

    elif len(supporting) >= min_sources:
        status = VerificationStatus.SUPPORTED
        explanation = (
            "Le nombre minimal de références distinctes est atteint. "
            "Leur contenu et leur indépendance restent à vérifier."
        )

    else:
        status = VerificationStatus.INSUFFICIENT
        explanation = (
            "Les preuves disponibles sont insuffisantes "
            "pour atteindre le seuil demandé."
        )

    return VerificationResult(
        claim=claim.strip(),
        status=status,
        supporting_sources=len(supporting),
        contradicting_sources=len(contradicting),
        explanation=explanation,
    )
     