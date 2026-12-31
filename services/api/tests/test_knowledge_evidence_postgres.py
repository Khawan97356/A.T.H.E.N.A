"""Test d'intégration PostgreSQL des preuves ATHENA."""

from contextlib import contextmanager

from sqlalchemy import text

from app.database.connection import engine
from app.services.knowledge import postgres_store
from app.services.knowledge.document_fetcher import calculate_document_hash
from app.services.knowledge.sources import create_knowledge_source
from app.services.knowledge.verification import (
    Evidence,
    VerificationStatus,
)


def test_add_evidence_postgres(monkeypatch):
    with engine.connect() as conn:
        transaction = conn.begin()

        class TestEngine:
            @contextmanager
            def begin(self):
                with conn.begin_nested():
                    yield conn

            @contextmanager
            def connect(self):
                yield conn

        monkeypatch.setattr(
            postgres_store,
            "engine",
            TestEngine(),
        )

        try:
            store = postgres_store.PostgresKnowledgeStore()

            knowledge_id = store.add(
                "ATHENA utilise Python.",
                VerificationStatus.INSUFFICIENT,
            )

            revision = store.get(knowledge_id)

            document_hash = calculate_document_hash("Contenu de test.")

            source = create_knowledge_source(
                title="Documentation de test",
                url="https://example.org/document",
                content_sha256=document_hash,
            )

            evidence = Evidence(
                source=source,
                supports_claim=True,
                excerpt="Extrait de test.",
            )

            evidence_id = store.add_evidence(
                str(revision["id"]),
                evidence,
            )

            result = conn.execute(
                text("""
                    SELECT
                        e.id,
                        e.excerpt,
                        e.supports_claim,
                        s.title,
                        s.url,
                        s.content_sha256
                    FROM knowledge_evidence e
                    JOIN knowledge_sources s
                        ON s.id = e.source_id
                    WHERE e.id = :evidence_id
                """),
                {"evidence_id": evidence_id},
            ).mappings().one()

            assert str(result["id"]) == evidence_id
            assert result["excerpt"] == "Extrait de test."
            assert result["supports_claim"] is True
            assert result["title"] == "Documentation de test"
            assert result["url"] == "https://example.org/document"
            assert result["content_sha256"] == document_hash

        finally:
            transaction.rollback()