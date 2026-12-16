from unittest.mock import MagicMock

from app.services import memory


def create_fake_connection(monkeypatch):

    conn = MagicMock()
    engine = MagicMock()

    engine.begin.return_value.__enter__.return_value = conn

    monkeypatch.setattr(
        memory,
        "engine",
        engine,
    )

    return conn


def test_save_conversation(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    memory.save_conversation(
        message="Bonjour ATHENA",
        response="Bonjour Khawan",
    )

    conn.execute.assert_called_once()

    params = conn.execute.call_args.args[1]

    assert params["message"] == "Bonjour ATHENA"
    assert params["response"] == "Bonjour Khawan"


def test_save_memories(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    memories = {
        "user_name": "Khawan",
        "project_name": "ATHENA",
    }

    count = memory.save_memories(memories)

    assert count == 2
    assert conn.execute.call_count == 2


def test_empty_memories(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    count = memory.save_memories({})

    assert count == 0
    conn.execute.assert_not_called()


def test_get_memory(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    conn.execute.return_value.scalar.return_value = (
        "Khawan"
    )

    result = memory.get_memory("user_name")

    assert result == "Khawan"


def test_update_memory(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    conn.execute.return_value.rowcount = 1

    updated = memory.update_memory(
        "location",
        "Kourou",
    )

    assert updated is True


def test_delete_memory(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    conn.execute.return_value.rowcount = 1

    deleted = memory.delete_memory(
        "location"
    )

    assert deleted is True


def test_delete_missing_memory(monkeypatch):

    conn = create_fake_connection(monkeypatch)

    conn.execute.return_value.rowcount = 0

    deleted = memory.delete_memory(
        "unknown_key"
    )

    assert deleted is False