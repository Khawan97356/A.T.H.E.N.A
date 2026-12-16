from app.services import context


def test_build_user_context(
    monkeypatch,
    sample_memories,
):

    def fake_get_memory(key):
        return sample_memories.get(key)

    monkeypatch.setattr(
        context,
        "get_memory",
        fake_get_memory,
    )

    result = context.build_user_context()

    assert "Khawan" in result
    assert "ATHENA" in result
    assert "français" in result
    assert "Kourou" in result


def test_empty_user_context(monkeypatch):

    monkeypatch.setattr(
        context,
        "get_memory",
        lambda key: None,
    )

    result = context.build_user_context()

    assert result == ""


def test_partial_user_context(monkeypatch):

    memories = {
        "user_name": "Khawan",
        "project_name": "ATHENA",
    }

    monkeypatch.setattr(
        context,
        "get_memory",
        lambda key: memories.get(key),
    )

    result = context.build_user_context()

    assert "Khawan" in result
    assert "ATHENA" in result

    assert "Localisation" not in result