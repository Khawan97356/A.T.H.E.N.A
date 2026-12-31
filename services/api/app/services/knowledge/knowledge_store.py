"""Stockage local non destructif des connaissances ATHENA."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from app.services.knowledge.verification import VerificationStatus


@dataclass(frozen=True)
class KnowledgeRevision:
    """Représente une version d'une connaissance."""

    claim: str
    status: VerificationStatus
    recorded_at: datetime


@dataclass
class KnowledgeRecord:
    """Connaissance accompagnée de son historique."""

    id: str
    claim: str
    status: VerificationStatus
    created_at: datetime
    updated_at: datetime
    revisions: list[KnowledgeRevision] = field(default_factory=list)


class KnowledgeStore:
    """Stockage temporaire en mémoire, sans suppression automatique."""

    def __init__(self):
        self._records: dict[str, KnowledgeRecord] = {}

    def add(
        self,
        claim: str,
        status: VerificationStatus,
    ) -> KnowledgeRecord:
        """Ajoute une connaissance sans écraser les précédentes."""

        if not claim or not claim.strip():
            raise ValueError("Une connaissance ne peut pas être vide.")

        now = datetime.now(timezone.utc)

        record = KnowledgeRecord(
            id=str(uuid4()),
            claim=claim.strip(),
            status=status,
            created_at=now,
            updated_at=now,
            revisions=[
                KnowledgeRevision(
                    claim=claim.strip(),
                    status=status,
                    recorded_at=now,
                )
            ],
        )

        self._records[record.id] = record

        return record

    def get(self, knowledge_id: str) -> KnowledgeRecord | None:
        """Récupère une connaissance."""

        return self._records.get(knowledge_id)

    def revise(
        self,
        knowledge_id: str,
        claim: str,
        status: VerificationStatus,
    ) -> KnowledgeRecord:
        """Ajoute une révision sans effacer les anciennes versions."""

        record = self.get(knowledge_id)

        if record is None:
            raise KeyError("Connaissance introuvable.")

        if not claim or not claim.strip():
            raise ValueError("Une révision ne peut pas être vide.")

        now = datetime.now(timezone.utc)

        record.claim = claim.strip()
        record.status = status
        record.updated_at = now

        record.revisions.append(
            KnowledgeRevision(
                claim=claim.strip(),
                status=status,
                recorded_at=now,
            )
        )

        return record

    def list_all(self) -> list[KnowledgeRecord]:
        """Retourne toutes les connaissances."""

        return list(self._records.values())