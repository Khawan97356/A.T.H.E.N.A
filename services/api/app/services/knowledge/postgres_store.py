"""Persistance PostgreSQL non destructive du Knowledge Engine ATHENA."""

from uuid import UUID, uuid4

from sqlalchemy import text

from app.database.connection import engine
from app.services.knowledge.verification import (
    Evidence,
    VerificationStatus,
)


class PostgresKnowledgeStore:
    """Stockage persistant avec conservation des révisions."""

    def add(
        self,
        claim: str,
        status: VerificationStatus,
        explanation: str | None = None,
    ) -> str:
        """Crée une connaissance et sa première révision."""

        if not isinstance(claim, str) or not claim.strip():
            raise ValueError("Une connaissance ne peut pas être vide.")

        knowledge_id = uuid4()
        revision_id = uuid4()

        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO knowledge_records (id)
                    VALUES (:id)
                """),
                {"id": knowledge_id},
            )

            conn.execute(
                text("""
                    INSERT INTO knowledge_revisions (
                        id,
                        knowledge_id,
                        revision_number,
                        claim,
                        verification_status,
                        explanation
                    )
                    VALUES (
                        :id,
                        :knowledge_id,
                        1,
                        :claim,
                        :status,
                        :explanation
                    )
                """),
                {
                    "id": revision_id,
                    "knowledge_id": knowledge_id,
                    "claim": claim.strip(),
                    "status": status.value,
                    "explanation": explanation,
                },
            )

        return str(knowledge_id)

    def get(self, knowledge_id: str) -> dict | None:
        """Récupère la dernière révision d'une connaissance."""

        parsed_id = UUID(knowledge_id)

        with engine.connect() as conn:
            row = conn.execute(
                text("""
                    SELECT
                        r.id,
                        r.knowledge_id,
                        r.revision_number,
                        r.claim,
                        r.verification_status,
                        r.explanation,
                        r.recorded_at
                    FROM knowledge_revisions r
                    WHERE r.knowledge_id = :knowledge_id
                    ORDER BY r.revision_number DESC
                    LIMIT 1
                """),
                {"knowledge_id": parsed_id},
            ).mappings().first()

        return dict(row) if row else None

    def revise(
        self,
        knowledge_id: str,
        claim: str,
        status: VerificationStatus,
        explanation: str | None = None,
    ) -> int:
        """Ajoute une révision sans modifier les anciennes versions."""

        if not isinstance(claim, str) or not claim.strip():
            raise ValueError("Une révision ne peut pas être vide.")

        parsed_id = UUID(knowledge_id)

        with engine.begin() as conn:
            exists = conn.execute(
                text("""
                    SELECT id
                    FROM knowledge_records
                    WHERE id = :knowledge_id
                    FOR UPDATE
                """),
                {"knowledge_id": parsed_id},
            ).scalar_one_or_none()

            if exists is None:
                raise KeyError("Connaissance introuvable.")

            current_number = conn.execute(
                text("""
                    SELECT COALESCE(MAX(revision_number), 0)
                    FROM knowledge_revisions
                    WHERE knowledge_id = :knowledge_id
                """),
                {"knowledge_id": parsed_id},
            ).scalar_one()

            next_number = current_number + 1

            conn.execute(
                text("""
                    INSERT INTO knowledge_revisions (
                        id,
                        knowledge_id,
                        revision_number,
                        claim,
                        verification_status,
                        explanation
                    )
                    VALUES (
                        :id,
                        :knowledge_id,
                        :revision_number,
                        :claim,
                        :status,
                        :explanation
                    )
                """),
                {
                    "id": uuid4(),
                    "knowledge_id": parsed_id,
                    "revision_number": next_number,
                    "claim": claim.strip(),
                    "status": status.value,
                    "explanation": explanation,
                },
            )

        return next_number

    def history(self, knowledge_id: str) -> list[dict]:
        """Retourne toutes les révisions dans l'ordre chronologique."""

        parsed_id = UUID(knowledge_id)

        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT
                        id,
                        knowledge_id,
                        revision_number,
                        claim,
                        verification_status,
                        explanation,
                        recorded_at
                    FROM knowledge_revisions
                    WHERE knowledge_id = :knowledge_id
                    ORDER BY revision_number ASC
                """),
                {"knowledge_id": parsed_id},
            ).mappings().all()

        return [dict(row) for row in rows]

    def add_evidence(
        self,
        revision_id: str,
        evidence: Evidence,
    ) -> str:
        """Associe une preuve à une révision sans modifier les données existantes."""

        if not isinstance(evidence, Evidence):
            raise TypeError("Une preuve valide est obligatoire.")

        if not evidence.excerpt or not evidence.excerpt.strip():
            raise ValueError("L'extrait de preuve ne peut pas être vide.")

        parsed_revision_id = UUID(revision_id)

        source_id = uuid4()
        evidence_id = uuid4()

        with engine.begin() as conn:
            revision_exists = conn.execute(
                text("""
                    SELECT id
                    FROM knowledge_revisions
                    WHERE id = :revision_id
                """),
                {"revision_id": parsed_revision_id},
            ).scalar_one_or_none()

            if revision_exists is None:
                raise KeyError("Révision introuvable.")

            conn.execute(
                text("""
                    INSERT INTO knowledge_sources (
                        id,
                        title,
                        url,
                        source_type,
                        retrieved_at,
                        content_sha256
                    )
                    VALUES (
                        :id,
                        :title,
                        :url,
                        :source_type,
                        :retrieved_at,
                        :content_sha256
                    )
                """),
                {
                    "id": source_id,
                    "title": evidence.source.title,
                    "url": evidence.source.url,
                    "source_type": evidence.source.source_type,
                    "retrieved_at": evidence.source.retrieved_at,
                    "content_sha256": evidence.source.content_sha256,
                },
            )

            conn.execute(
                text("""
                    INSERT INTO knowledge_evidence (
                        id,
                        revision_id,
                        source_id,
                        supports_claim,
                        excerpt
                    )
                    VALUES (
                        :id,
                        :revision_id,
                        :source_id,
                        :supports_claim,
                        :excerpt
                    )
                """),
                {
                    "id": evidence_id,
                    "revision_id": parsed_revision_id,
                    "source_id": source_id,
                    "supports_claim": evidence.supports_claim,
                    "excerpt": evidence.excerpt.strip(),
                },
            )

        return str(evidence_id)

    def get_evidence(
        self,
        knowledge_id: str,
        *,
        include_history: bool = False,
    ) -> list[dict]:
        """Récupère les preuves de la dernière révision ou de tout l'historique.

        Les preuves sont des données enregistrées, pas des faits vérifiés.
        """

        parsed_id = UUID(knowledge_id)

        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT
                        e.id AS evidence_id,
                        e.revision_id,
                        r.revision_number,
                        r.claim,
                        r.verification_status,
                        e.supports_claim,
                        e.excerpt,
                        s.id AS source_id,
                        s.title AS source_title,
                        s.url AS source_url,
                        s.source_type,
                        s.retrieved_at,
                        s.content_sha256,
                        e.recorded_at
                    FROM knowledge_evidence e
                    JOIN knowledge_revisions r
                        ON r.id = e.revision_id
                    JOIN knowledge_sources s
                        ON s.id = e.source_id
                    WHERE r.knowledge_id = :knowledge_id
                      AND (
                          :include_history = TRUE
                          OR r.revision_number = (
                              SELECT MAX(r2.revision_number)
                              FROM knowledge_revisions r2
                              WHERE r2.knowledge_id = :knowledge_id
                          )
                      )
                    ORDER BY
                        r.revision_number DESC,
                        e.recorded_at ASC,
                        e.id ASC
                """),
                {
                    "knowledge_id": parsed_id,
                    "include_history": include_history,
                },
            ).mappings().all()

        return [dict(row) for row in rows]

        return str(evidence_id)