"""Orchestration de l'apprentissage contrôlé d'ATHENA."""

from dataclasses import dataclass

from app.services.knowledge.knowledge_store import (
    KnowledgeRecord,
    KnowledgeStore,
)
from app.services.knowledge.postgres_store import PostgresKnowledgeStore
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


@dataclass(frozen=True)
class PostgresLearningResult:
    """Résultat d'un apprentissage persisté dans PostgreSQL."""

    knowledge_id: str
    revision_id: str
    evidence_ids: list[str]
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

    def learn_persistent(
        self,
        claim: str,
        evidences: list[Evidence],
        *,
        postgres_store: PostgresKnowledgeStore | None = None,
        min_sources: int = 2,
    ) -> PostgresLearningResult:
        """Vérifie une affirmation puis persiste la connaissance et ses preuves."""

        verification = verify_knowledge(
            claim,
            evidences,
            min_sources=min_sources,
        )

        store = (
            postgres_store
            if postgres_store is not None
            else PostgresKnowledgeStore()
        )
        knowledge_id = store.add(
            claim=verification.claim,
            status=verification.status,
            explanation=verification.explanation,
        )
        revision = store.get(knowledge_id)
        if revision is None:
            raise RuntimeError("Révision initiale introuvable après insertion.")

        revision_id = str(revision["id"])
        evidence_ids: list[str] = []

        for evidence in evidences:
            if not evidence.excerpt or not evidence.excerpt.strip():
                continue
            evidence_ids.append(store.add_evidence(revision_id, evidence))

        return PostgresLearningResult(
            knowledge_id=knowledge_id,
            revision_id=revision_id,
            evidence_ids=evidence_ids,
            verification=verification,
        )