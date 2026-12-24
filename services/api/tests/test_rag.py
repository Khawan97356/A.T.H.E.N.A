from app.services import brain

from types import SimpleNamespace

def test_hybrid_rag(monkeypatch):

    structured_memory = (
        "Nom utilisateur : Khawan\n"
        "Projet principal : ATHENA\n"
        "Langue : français"
    )

    semantic_memory = (
        "Khawan souhaite devenir "
        "développeur au Canada."
    )

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: structured_memory,
    )

    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        lambda message, limit: semantic_memory,
    )

    monkeypatch.setattr(
        brain,
        "get_recent_conversations",
        lambda limit: [],
    )

    captured_messages = []

    def fake_chat(model, messages, options, tools=None, **kwargs):

        captured_messages.extend(messages)

        return SimpleNamespace(
            message=SimpleNamespace(
                content=(
                    "Tu développes ATHENA et "
                    "souhaites devenir développeur "
                    "au Canada."
                ),
                tool_calls=[],
            )
        )

    monkeypatch.setattr(
        brain,
        "chat",
        fake_chat,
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

    answer = brain.ask_athena(
        "Quels sont mes projets ?"
    )

    system_prompt = captured_messages[0]["content"]

    assert "Khawan" in system_prompt
    assert "ATHENA" in system_prompt
    assert "Canada" in system_prompt
    assert "français" in system_prompt

    assert "Canada" in answer
    assert "ATHENA" in answer


def test_user_question_is_last_message(monkeypatch):

    monkeypatch.setattr(
        brain,
        "build_user_context",
        lambda: "",
    )

    monkeypatch.setattr(
        brain,
        "get_semantic_context",
        lambda message, limit: "",
    )

    monkeypatch.setattr(
        brain,
        "get_recent_conversations",
        lambda limit: [
            ("Bonjour", "Bonjour Khawan"),
        ],
    )

    messages_received = []

    def fake_chat(model, messages, options, tools=None, **kwargs):

        messages_received.extend(messages)

        return SimpleNamespace(
            message=SimpleNamespace(
                content="Je vais bien.",
                tool_calls=[],
            )
        )

    monkeypatch.setattr(
        brain,
        "chat",
        fake_chat,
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

    brain.ask_athena(
        "Comment vas-tu ?"
    )

    assert messages_received[-1] == {
        "role": "user",
        "content": "Comment vas-tu ?",
    }

    assert messages_received[1] == {
        "role": "user",
        "content": "Bonjour",
    }

    assert messages_received[2] == {
        "role": "assistant",
        "content": "Bonjour Khawan",
    }