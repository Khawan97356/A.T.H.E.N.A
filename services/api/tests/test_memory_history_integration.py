"""Tests d'intégration de l'historique PostgreSQL."""

from uuid import uuid4

from sqlalchemy import text

from app.database.connection import engine
from app.services import memory

from contextlib import contextmanager


def test_memory_history_integration(monkeypatch):
    key = f"athena_test_{uuid4().hex}"

    with engine.connect() as conn:
        transaction = conn.begin()

        class TestEngine:
            @contextmanager
            def begin(self):
                with conn.begin_nested():
                    yield conn

        monkeypatch.setattr(memory, "engine", TestEngine())

        try:
            # 1. Création
            assert memory.save_memories({key: "Kourou"}) == 1

            # 2. Modification
            assert memory.save_memories({key: "Cayenne"}) == 1

            # 3. Même valeur : aucun nouvel historique
            assert memory.save_memories({key: "Cayenne"}) == 1

            current = conn.execute(
                text("""
                    SELECT memory_value
                    FROM memories
                    WHERE memory_key = :key
                """),
                {"key": key},
            ).scalar_one()

            history = conn.execute(
                text("""
                    SELECT old_value, new_value
                    FROM memory_history
                    WHERE memory_key = :key
                """),
                {"key": key},
            ).fetchall()

            assert current == "Cayenne"
            assert len(history) == 1
            assert history[0] == ("Kourou", "Cayenne")

        finally:
            transaction.rollback()