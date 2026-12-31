"""Tests d'intégration PostgreSQL du Knowledge Engine."""

from contextlib import contextmanager

from sqlalchemy import text

from app.database.connection import engine
from app.services.knowledge import postgres_store
from app.services.knowledge.verification import VerificationStatus


def test_knowledge_postgres_integration(monkeypatch):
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

            first = store.get(knowledge_id)

            assert first is not None
            assert first["claim"] == "ATHENA utilise Python."
            assert first["revision_number"] == 1

            revision_number = store.revise(
                knowledge_id,
                "ATHENA utilise Python et FastAPI.",
                VerificationStatus.SUPPORTED,
            )

            assert revision_number == 2

            current = store.get(knowledge_id)

            assert current["claim"] == "ATHENA utilise Python et FastAPI."

            history = store.history(knowledge_id)

            assert len(history) == 2
            assert history[0]["claim"] == "ATHENA utilise Python."
            assert history[1]["claim"] == "ATHENA utilise Python et FastAPI."

        finally:
            transaction.rollback()