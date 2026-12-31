"""Orchestration de l'apprentissage contrôlé d'ATHENA."""

from dataclasses import dataclass

from app.services.knowledge.knowledge_store import (
    KnowledgeRecord,
    KnowledgeStore,
)
from app.services.knowledge.verification import (
    Evidence,
    VerificationResult,
    verify_knowledge,
)


@dataclass(frozen=True)
class LearningResult:
    """Résultat d'une tentative d'apprentissage."""

    knowledge: KnowledgeRecord
    verification: VerificationResult


class KnowledgeLearningEngine:
    """Coordonne la vérification et le stockage des connaissances."""

    def __init__(self, store: KnowledgeStore | None = None):
        self.store = store if store is not None else KnowledgeStore()

    def learn(
        self,
        claim: str,
        evidences: list[Evidence],
        *,
        min_sources: int = 2,
    ) -> LearningResult:
        """Enregistre une connaissance candidate avec son statut."""

        verification = verify_knowledge(
            claim,
            evidences,
            min_sources=min_sources,
        )

        knowledge = self.store.add(
            claim=verification.claim,
            status=verification.status,
        )

        return LearningResult(
            knowledge=knowledge,
            verification=verification,
        )