from fastapi.testclient import TestClient

from app.main import app
from app.services import main as main_module

client = TestClient(app, headers={"Authorization": "Bearer athena-test-token-local",})

SESSION = {
    "session_id": "session-1",
    "title": "Bonjour ATHENA",
    "summary": "Résumé de la session : 1 échange.",
    "message_count": 1,
    "started_at": None,
    "updated_at": None,
    "ended_at": None,
}


def test_list_sessions(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "get_sessions",
        lambda limit: [SESSION],
    )

    response = client.get("/sessions")

    assert response.status_code == 200
    assert response.json() == {"sessions": [SESSION]}


def test_session_detail(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "get_session",
        lambda session_id: dict(SESSION),
    )
    monkeypatch.setattr(
        main_module,
        "get_session_conversations",
        lambda session_id: [
            {
                "message": "Bonjour ATHENA",
                "response": "Bonjour Khawan",
                "created_at": None,
            }
        ],
    )

    response = client.get("/sessions/session-1")

    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "session-1"
    assert data["conversations"][0]["message"] == "Bonjour ATHENA"


def test_session_detail_inconnue(monkeypatch):
    monkeypatch.setattr(main_module, "get_session", lambda session_id: None)

    response = client.get("/sessions/inconnue")

    assert response.status_code == 404


def test_end_session(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "end_session",
        lambda session_id: {
            **SESSION,
            "ended_at": "2026-12-21T10:00:00+00:00",
        },
    )

    response = client.post("/sessions/session-1/end")

    assert response.status_code == 200
    assert response.json()["ended_at"] == "2026-12-21T10:00:00+00:00"


def test_end_session_inconnue(monkeypatch):
    monkeypatch.setattr(main_module, "end_session", lambda session_id: None)

    response = client.post("/sessions/inconnue/end")

    assert response.status_code == 404


def test_chat_refuse_session_id_invalide():
    response = client.post(
        "/chat",
        json={"message": "Bonjour", "session_id": "session invalide !"},
    )

    assert response.status_code == 422


def test_chat_transmet_session_id(monkeypatch):
    received = {}

    def fake_ask(message, session_id=None):
        received["message"] = message
        received["session_id"] = session_id
        return "Bonjour Khawan"

    monkeypatch.setattr(main_module, "ask_athena", fake_ask)
    monkeypatch.setattr(main_module, "remember", lambda message: {})

    response = client.post(
        "/chat",
        json={"message": "Bonjour", "session_id": "session-1"},
    )

    assert response.status_code == 200
    assert received == {
        "message": "Bonjour",
        "session_id": "session-1",
    }
