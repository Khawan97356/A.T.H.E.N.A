"""Tests de l'authentification locale optionnelle par jeton Bearer."""

from fastapi.testclient import TestClient

from app.main import app
from app.services import main as main_module

client = TestClient(app)


def test_auth_disabled_when_token_not_configured(monkeypatch):
    monkeypatch.delenv("ATHENA_API_TOKEN", raising=False)

    response = client.get("/tools")
    assert response.status_code == 200


def test_auth_protects_api_endpoints_when_configured(monkeypatch):
    monkeypatch.setenv("ATHENA_API_TOKEN", "super-secret-token")
    monkeypatch.setattr(main_module, "check_database", lambda: True)
    monkeypatch.setattr(main_module, "check_ollama", lambda: False)
    monkeypatch.setattr(main_module, "check_qdrant", lambda: False)

    # Les routes de vie et de santé restent accessibles.
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200

    # Sans jeton : 401
    missing = client.get("/tools")
    assert missing.status_code == 401
    assert missing.headers.get("www-authenticate") == "Bearer"

    # Mauvais jeton : 401
    invalid = client.get(
        "/tools",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert invalid.status_code == 401

    # Mauvais schéma : 401
    bad_scheme = client.get(
        "/tools",
        headers={"Authorization": "Basic super-secret-token"},
    )
    assert bad_scheme.status_code == 401

    # Bon jeton : 200
    ok = client.get(
        "/tools/config",
        headers={"Authorization": "Bearer super-secret-token"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["auth_enabled"] is True
    assert data["allow_write"] is False
    assert data["sensitive_enabled"] is False
