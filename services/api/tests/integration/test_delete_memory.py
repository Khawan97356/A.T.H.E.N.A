from fastapi.testclient import TestClient

from app.main import app
from app.services.memory import (
    save_memory,
    get_memory,
)

client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)


def test_memory_lifecycle():

    save_memory(
        "integration_lifecycle",
        "initial"
    )

    assert (
        get_memory("integration_lifecycle")
        == "initial"
    )

    response = client.put(
        "/memories/integration_lifecycle",
        json={
            "value": "updated"
        }
    )

    assert response.json()["success"]

    assert (
        get_memory("integration_lifecycle")
        == "updated"
    )

    response = client.delete(
        "/memories/integration_lifecycle"
    )

    assert response.json()["success"]

    assert (
        get_memory("integration_lifecycle")
        is None
    )
