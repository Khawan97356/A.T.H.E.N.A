"""Tests de brain.py.

Le simple import ci-dessous est le test de non-régression du bug du commit
d7d21db : un appel au niveau module levait NameError au démarrage.
"""

from app.services import brain
import app.services.brain as brain

from types import SimpleNamespace


def test_remember_enregistre_les_souvenirs(monkeypatch):
    saved = {}

    monkeypatch.setattr(
        brain,
        "extract_memories_with_llm",
        lambda message: {"user_name": "Khawan"},
    )
    monkeypatch.setattr(
        brain,
        "save_memories",
        lambda memories: saved.update(memories),
    )

    assert brain.remember("Je m'appelle Khawan") == {"user_name": "Khawan"}
    assert saved == {"user_name": "Khawan"}


def test_remember_sans_souvenir_n_ecrit_pas(monkeypatch):
    def _boom(memories):
        raise AssertionError("save_memories ne doit pas être appelée")

    monkeypatch.setattr(brain, "extract_memories_with_llm", lambda message: {})
    monkeypatch.setattr(brain, "save_memories", _boom)

    assert brain.remember("Quel temps fait-il ?") == {}


def test_remember_ne_leve_pas_si_la_base_echoue(monkeypatch):
    def _boom(memories):
        raise RuntimeError("postgres down")

    monkeypatch.setattr(
        brain,
        "extract_memories_with_llm",
        lambda message: {"user_name": "Khawan"},
    )
    monkeypatch.setattr(brain, "save_memories", _boom)

    assert brain.remember("Je m'appelle Khawan") == {}

def test_brain_response(
    monkeypatch,
    sample_conversations,
):

    calls = {
        "conversation_saved": False,
        "vector_saved": False,
    }

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: "Nom utilisateur : Khawan",
    )

    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        lambda message, limit: (
            "Khawan veut devenir développeur au Canada."
        ),
    )

    monkeypatch.setattr(
        brain,
        "get_recent_conversations",
        lambda limit: sample_conversations,
    )

    def fake_chat(model, messages, options, tools=None):

        assert model == "qwen3:8b"

        system = messages[0]["content"]

        assert "Khawan" in system
        assert "Canada" in system

        assert messages[-1] == {
            "role": "user",
            "content": "Quels sont mes objectifs ?",
        }

        return SimpleNamespace(
            message=SimpleNamespace(
                content=(
                    "Tu souhaites devenir "
                    "développeur au Canada."
                ),
                tool_calls=[],
            )
        )

    monkeypatch.setattr(
        brain,
        "chat",
        fake_chat,
    )

    def fake_save_conversation(message, response):
        calls["conversation_saved"] = True

    monkeypatch.setattr(
        brain,
        "save_conversation",
        fake_save_conversation,
    )

    def fake_store_memory(text):
        calls["vector_saved"] = True

    monkeypatch.setattr(
        brain,
        "store_memory",
        fake_store_memory,
    )

    answer = brain.ask_athena(
        "Quels sont mes objectifs ?"
    )

    assert "Canada" in answer

    assert calls["conversation_saved"]
    assert calls["vector_saved"]


def test_brain_without_qdrant(monkeypatch):

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: "Nom utilisateur : Khawan",
    )

    def unavailable_qdrant(message, limit):
        raise ConnectionError("Qdrant indisponible")

    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        unavailable_qdrant,
    )

    monkeypatch.setattr(
        brain,
        "get_recent_conversations",
        lambda limit: [],
    )

    monkeypatch.setattr(
        brain,
        "chat",
        lambda model, messages, options, tools=None: SimpleNamespace(
            message=SimpleNamespace(
                content="Bonjour Khawan.",
                tool_calls=[],
            )
        ),
    )

    monkeypatch.setattr(
        brain,
        "save_conversation",
        lambda message, response: None,
    )

    monkeypatch.setattr(
        brain,
        "store_memory",
        lambda text: None,
    )

    answer = brain.ask_athena("Bonjour")

    assert answer == "Bonjour Khawan."


def test_remember(monkeypatch):

    saved = {}

    monkeypatch.setattr(
        brain,
        "extract_memories_with_llm",
        lambda message: {
            "technologies": "React, Python",
        },
    )

    def fake_save_memories(memories):
        saved.update(memories)

    monkeypatch.setattr(
        brain,
        "save_memories",
        fake_save_memories,
    )

    result = brain.remember(
        "Je travaille avec React et Python."
    )

    assert result["technologies"] == "React, Python"

    assert saved["technologies"] == "React, Python"