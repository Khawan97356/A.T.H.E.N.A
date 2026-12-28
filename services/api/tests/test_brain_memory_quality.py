from app.services import brain


def test_semantic_memory_stores_only_user_statement(monkeypatch):
    saved = []

    monkeypatch.setattr(
        brain,
        "save_conversation",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        brain,
        "store_memory",
        lambda text, **kwargs: saved.append((text, kwargs)),
    )

    brain._persist_exchange(
        message="Je développe ATHENA avec Python et FastAPI.",
        answer="ATHENA utilise Java.",
        session_id="test-session",
    )

    assert len(saved) == 1

    text, metadata = saved[0]

    assert text == "Utilisateur : Je développe ATHENA avec Python et FastAPI."
    assert "ATHENA utilise Java" not in text
    assert metadata["source"] == "user"
    assert metadata["memory_type"] == "user_statement"
