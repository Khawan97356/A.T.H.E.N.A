import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.services.memory import save_conversation

client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)


def test_session_resume_de_fin():
    session_key = f"integration-{uuid.uuid4().hex[:12]}"

    save_conversation("Bonjour", "Salut", session_id=session_key)
    save_conversation(
        "Quel est mon projet ?",
        "Ton projet est ATHENA.",
        session_id=session_key,
    )

    detail = client.get(f"/sessions/{session_key}")
    assert detail.status_code == 200
    data = detail.json()
    assert data["message_count"] == 2
    assert len(data["conversations"]) == 2

    ended = client.post(f"/sessions/{session_key}/end")
    assert ended.status_code == 200
    summary_data = ended.json()
    assert summary_data["ended_at"] is not None
    assert "2 échanges" in summary_data["summary"]

    again = client.post(f"/sessions/{session_key}/end")
    assert again.status_code == 200
    assert again.json()["summary"] == summary_data["summary"]
