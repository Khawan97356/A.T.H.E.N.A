from fastapi.testclient import TestClient
from app.services.memory import save_memory

from app.main import app

client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)


def test_get_memories():

    response = client.get(
        "/memories"
    )

    assert response.status_code == 200

    data = response.json()

    assert "memories" in data
    assert isinstance(data["memories"], list)

def test_health():

    response = client.get(
        "/health"
    )

    assert response.status_code == 200

    data = response.json()

    assert "database" in data
    assert data["database"] is True

def test_update_memory():

    save_memory(
        "integration_api_update",
        "Kourou"
    )

    response = client.put(
        "/memories/integration_api_update",
        json={
            "value": "Cayenne"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True

def test_delete_memory():

    save_memory(
        "integration_delete",
        "test"
    )

    response = client.delete(
        "/memories/integration_delete"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True