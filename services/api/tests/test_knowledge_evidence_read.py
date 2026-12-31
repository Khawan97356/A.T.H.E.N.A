"""Test PostgreSQL de consultation des preuves ATHENA."""

from contextlib import contextmanager

from app.database.connection import engine
from app.services.knowledge import postgres_store
from app.services.knowledge.document_fetcher import calculate_document_hash
from app.services.knowledge.sources import create_knowledge_source
from app.services.knowledge.verification import (
    Evidence,
    VerificationStatus,
)


def test_get_evidence_current_and_history(monkeypatch):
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

            first_revision = store.get(knowledge_id)

            old_hash = calculate_document_hash("Ancien contenu.")
            new_hash = calculate_document_hash("Nouveau contenu.")

            first_evidence = Evidence(
                source=create_knowledge_source(
                    title="Ancienne source",
                    url="https://example.org/old",
                    content_sha256=old_hash,
                ),
                supports_claim=True,
                excerpt="Ancienne preuve.",
            )

            store.add_evidence(
                str(first_revision["id"]),
                first_evidence,
            )

            store.revise(
                knowledge_id,
                "ATHENA utilise Python et FastAPI.",
                VerificationStatus.SUPPORTED,
            )

            second_revision = store.get(knowledge_id)

            second_evidence = Evidence(
                source=create_knowledge_source(
                    title="Nouvelle source",
                    url="https://example.org/new",
                    content_sha256=new_hash,
                ),
                supports_claim=True,
                excerpt="Nouvelle preuve.",
            )

            store.add_evidence(
                str(second_revision["id"]),
                second_evidence,
            )

            # Par défaut : uniquement les preuves de la dernière révision.
            current = store.get_evidence(knowledge_id)

            assert len(current) == 1
            assert current[0]["excerpt"] == "Nouvelle preuve."
            assert current[0]["revision_number"] == 2
            assert current[0]["content_sha256"] == new_hash

            # Avec l'historique : toutes les preuves sont accessibles.
            history = store.get_evidence(
                knowledge_id,
                include_history=True,
            )

            assert len(history) == 2

            assert {
                item["excerpt"]
                for item in history
            } == {
                "Ancienne preuve.",
                "Nouvelle preuve.",
            }

            assert {
                item["content_sha256"]
                for item in history
            } == {
                old_hash,
                new_hash,
            }

        finally:
            transaction.rollback()