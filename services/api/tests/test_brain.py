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

    def fake_chat(model, messages, options, tools=None, **kwargs):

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

    def fake_store_memory(
        text,
        source="user",
        session_id=None,
        memory_type="user_statement",
    ):
        assert text == "Utilisateur : Quels sont mes objectifs ?"
        assert source == "user"
        assert session_id is None
        assert memory_type == "user_statement"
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
        lambda model, messages, options, tools=None, **kwargs: SimpleNamespace(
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


def test_brain_executes_read_tool_call(monkeypatch):
    monkeypatch.setattr(brain, "build_user_context", lambda: "")
    monkeypatch.setattr(brain, "get_semantic_context", lambda message, limit: "")
    monkeypatch.setattr(brain, "get_recent_conversations", lambda limit: [])
    monkeypatch.setattr(brain, "save_conversation", lambda message, response: None)
    monkeypatch.setattr(brain, "store_memory", lambda text: None)

    calls = []

    def fake_chat(model, messages, options, tools=None, **kwargs):
        calls.append({"messages": list(messages), "tools": tools})

        if len(calls) == 1:
            assert any(
                tool["function"]["name"] == "search_docs"
                for tool in tools
            )
            return SimpleNamespace(
                message=SimpleNamespace(
                    content="",
                    tool_calls=[
                        SimpleNamespace(
                            function=SimpleNamespace(
                                name="search_docs",
                                arguments={"query": "qdrant"},
                            )
                        )
                    ],
                )
            )

        tool_messages = [m for m in messages if m.get("role") == "tool"]
        assert len(tool_messages) == 1
        assert tool_messages[0]["tool_name"] == "search_docs"
        assert '"success": true' in tool_messages[0]["content"]

        return SimpleNamespace(
            message=SimpleNamespace(
                content="Qdrant sert à la mémoire sémantique.",
                tool_calls=[],
            )
        )

    monkeypatch.setattr(brain, "chat", fake_chat)

    answer = brain.ask_athena("À quoi sert Qdrant ?")

    assert answer == "Qdrant sert à la mémoire sémantique."
    assert len(calls) == 2


def test_brain_refuses_sensitive_and_unknown_tools(monkeypatch):
    from app.services.tools.base import BaseTool, PermissionLevel

    class TempSensitiveTool(BaseTool):
        @property
        def name(self) -> str:
            return "temp_sensitive"

        @property
        def permission(self) -> PermissionLevel:
            return PermissionLevel.SENSITIVE

        def execute(self, **kwargs) -> dict:
            raise AssertionError("Ne doit jamais être exécuté depuis /chat")

    monkeypatch.setitem(
        brain.tool_manager.tools,
        "temp_sensitive",
        TempSensitiveTool(),
    )

    assert brain._execute_tool("unknown_tool", {}) == {
        "success": False,
        "error": "Outil inconnu",
    }
    assert brain._execute_tool("temp_sensitive", {}) == {
        "success": False,
        "error": "Outil non autorisé",
    }


def test_brain_stream_with_tool_call(monkeypatch):
    monkeypatch.setattr(brain, "build_user_context", lambda: "")
    monkeypatch.setattr(brain, "get_semantic_context", lambda message, limit: "")
    monkeypatch.setattr(brain, "get_recent_conversations", lambda limit: [])
    saved = {}
    monkeypatch.setattr(
        brain,
        "save_conversation",
        lambda message, response: saved.update(
            {"message": message, "response": response}
        ),
    )
    monkeypatch.setattr(brain, "store_memory", lambda text: None)

    def fake_chat(model, messages, options, tools=None, stream=False, **kwargs):
        if not stream:
            return SimpleNamespace(
                message=SimpleNamespace(
                    content="",
                    tool_calls=[
                        SimpleNamespace(
                            function=SimpleNamespace(
                                name="search_docs",
                                arguments={"query": "qdrant"},
                            )
                        )
                    ],
                )
            )
        return iter([
            {"message": {"content": "Qdrant "}},
            {"message": {"content": "stocke les vecteurs."}},
        ])

    monkeypatch.setattr(brain, "chat", fake_chat)

    events = list(brain.ask_athena_stream("À quoi sert Qdrant ?"))

    assert events[0]["type"] == "tool"
    assert events[0]["tool"] == "search_docs"
    assert events[1] == {"type": "delta", "content": "Qdrant "}
    assert events[2] == {"type": "delta", "content": "stocke les vecteurs."}
    assert events[3] == {
        "type": "done",
        "response": "Qdrant stocke les vecteurs.",
    }
    assert saved == {
        "message": "À quoi sert Qdrant ?",
        "response": "Qdrant stocke les vecteurs.",
    }