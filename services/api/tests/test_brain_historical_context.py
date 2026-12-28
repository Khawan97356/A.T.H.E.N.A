"""Tests du contexte historique dans le cerveau ATHENA."""

from app.services import brain


def test_historical_context_injected(monkeypatch):
    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        lambda message, limit=5: "",
    )

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: "Nom utilisateur : Khawan",
    )

    monkeypatch.setattr(
        brain,
        "build_historical_context",
        lambda message: "Historique de project_name : v0.7 → v0.8.",
    )

    monkeypatch.setattr(
        brain,
        "_history",
        lambda: [],
    )

    messages = brain._prepare_chat_messages(
        "Comment mon projet a évolué ?"
    )

    system = messages[0]["content"]

    assert "HISTORIQUE DES SOUVENIRS" in system
    assert "v0.7 → v0.8" in system


def test_no_historical_context_for_normal_question(monkeypatch):
    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        lambda message, limit=5: "",
    )

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: "Nom utilisateur : Khawan",
    )

    monkeypatch.setattr(
        brain,
        "build_historical_context",
        lambda message: "",
    )

    monkeypatch.setattr(
        brain,
        "_history",
        lambda: [],
    )

    messages = brain._prepare_chat_messages(
        "Bonjour ATHENA"
    )

    system = messages[0]["content"]

    assert "HISTORIQUE DES SOUVENIRS" not in system