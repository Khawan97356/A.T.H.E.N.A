from app.services.memory import save_memory


def test_update_memory():

    save_memory(
        "integration_test_update",
        "Kourou"
    )

    response = client.put(
        "/memories/integration_test_update",
        json={
            "value": "Cayenne"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True