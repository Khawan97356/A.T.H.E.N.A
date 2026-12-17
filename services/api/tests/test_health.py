from unittest.mock import MagicMock

import ollama

from app.services import health, vector_store


def test_check_database_ok(monkeypatch):
    monkeypatch.setattr(health, "engine", MagicMock())

    assert health.check_database() is True


def test_check_database_ko(monkeypatch):
    engine = MagicMock()
    engine.begin.side_effect = RuntimeError("base éteinte")

    monkeypatch.setattr(health, "engine", engine)

    assert health.check_database() is False


def test_check_ollama_ok(monkeypatch):
    client = MagicMock()

    monkeypatch.setattr(ollama, "Client", MagicMock(return_value=client))

    assert health.check_ollama() is True
    client.list.assert_called_once()


def test_check_ollama_ko(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "Client",
        MagicMock(side_effect=RuntimeError("serveur éteint")),
    )

    assert health.check_ollama() is False


def test_check_qdrant_ok(monkeypatch):
    monkeypatch.setattr(vector_store, "client", MagicMock())

    assert health.check_qdrant() is True


def test_check_qdrant_ko(monkeypatch):
    client = MagicMock()
    client.get_collections.side_effect = RuntimeError("qdrant éteint")

    monkeypatch.setattr(vector_store, "client", client)

    assert health.check_qdrant() is False
