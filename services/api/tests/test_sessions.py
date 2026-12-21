from unittest.mock import MagicMock

from app.services import memory, sessions


def create_fake_connection(monkeypatch):
    conn = MagicMock()
    engine = MagicMock()
    engine.begin.return_value.__enter__.return_value = conn

    monkeypatch.setattr(sessions, "engine", engine)

    return conn


def test_build_session_title():
    assert sessions.build_session_title("Bonjour ATHENA") == "Bonjour ATHENA"

    long_title = sessions.build_session_title("x" * 200)

    assert len(long_title) <= sessions.MAX_TITLE_LENGTH
    assert long_title.endswith("…")


def test_build_session_summary():
    summary = sessions.build_session_summary([
        ("Bonjour ATHENA", "Bonjour Khawan"),
        ("Quel est mon projet ?", "Ton projet est ATHENA."),
    ])

    assert "2 échanges" in summary
    assert "Début : Bonjour ATHENA" in summary
    assert "Dernière question : Quel est mon projet ?" in summary
    assert "Dernière réponse : Ton projet est ATHENA." in summary


def test_build_session_summary_vide():
    assert sessions.build_session_summary([]) == ""


def test_touch_session_cree_ou_met_a_jour(monkeypatch):
    conn = create_fake_connection(monkeypatch)
    conn.execute.return_value.scalar_one.return_value = 7

    session_id = sessions.touch_session(conn, "session-1", "Bonjour")

    assert session_id == 7
    params = conn.execute.call_args.args[1]
    assert params["key"] == "session-1"
    assert params["title"] == "Bonjour"


def test_get_sessions(monkeypatch):
    conn = create_fake_connection(monkeypatch)
    conn.execute.return_value.mappings.return_value.all.return_value = [
        {
            "session_key": "session-1",
            "title": "Bonjour",
            "summary": "Résumé",
            "message_count": 2,
            "started_at": None,
            "updated_at": None,
            "ended_at": None,
        }
    ]

    result = sessions.get_sessions(limit=5)

    assert result == [
        {
            "session_id": "session-1",
            "title": "Bonjour",
            "summary": "Résumé",
            "message_count": 2,
            "started_at": None,
            "updated_at": None,
            "ended_at": None,
        }
    ]


def test_end_session_inconnue(monkeypatch):
    conn = create_fake_connection(monkeypatch)
    conn.execute.return_value.mappings.return_value.first.return_value = None

    assert sessions.end_session("inconnue") is None


def test_end_session_enregistre_le_resume(monkeypatch):
    conn = create_fake_connection(monkeypatch)

    current = MagicMock()
    current.mappings.return_value.first.return_value = {
        "id": 3,
        "ended_at": None,
    }
    exchanges = MagicMock()
    exchanges.all.return_value = [
        ("Bonjour", "Salut"),
        ("Merci", "Avec plaisir"),
    ]
    updated = MagicMock()
    updated.mappings.return_value.one.return_value = {
        "session_key": "session-1",
        "title": "Bonjour",
        "summary": "Résumé calculé",
        "message_count": 2,
        "started_at": None,
        "updated_at": None,
        "ended_at": None,
    }
    conn.execute.side_effect = [current, exchanges, updated]

    result = sessions.end_session("session-1")

    assert result["summary"] == "Résumé calculé"
    update_params = conn.execute.call_args_list[2].args[1]
    assert update_params["id"] == 3
    assert "2 échanges" in update_params["summary"]


def test_end_session_deja_terminee_est_idempotente(monkeypatch):
    conn = create_fake_connection(monkeypatch)

    current = MagicMock()
    current.mappings.return_value.first.return_value = {
        "id": 3,
        "ended_at": "2026-12-21T10:00:00+00:00",
    }
    existing = MagicMock()
    existing.mappings.return_value.one.return_value = {
        "session_key": "session-1",
        "title": "Bonjour",
        "summary": "Résumé déjà enregistré",
        "message_count": 2,
        "started_at": None,
        "updated_at": None,
        "ended_at": "2026-12-21T10:00:00+00:00",
    }
    conn.execute.side_effect = [current, existing]

    result = sessions.end_session("session-1")

    assert result["summary"] == "Résumé déjà enregistré"
    assert conn.execute.call_count == 2


def test_save_conversation_rattache_la_session(monkeypatch):
    conn = MagicMock()
    engine = MagicMock()
    engine.begin.return_value.__enter__.return_value = conn
    monkeypatch.setattr(memory, "engine", engine)
    monkeypatch.setattr(
        memory,
        "touch_session",
        lambda conn, session_key, first_message: 42,
    )

    memory.save_conversation(
        message="Bonjour ATHENA",
        response="Bonjour Khawan",
        session_id="session-1",
    )

    conn.execute.assert_called_once()
    params = conn.execute.call_args.args[1]
    assert params == {
        "message": "Bonjour ATHENA",
        "response": "Bonjour Khawan",
        "session_id": 42,
    }
