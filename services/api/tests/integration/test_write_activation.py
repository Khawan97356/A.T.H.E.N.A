"""Tests d'intégration de l'activation contrôlée des écritures.

PostgreSQL est requis (DATABASE_URL). Les sondes vérifient l'audit et la
chaîne d'approbation, puis une écriture est exécutée via /actions/*.
"""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.connection import engine
from app.main import app
from app.repositories.actions import AUDIT_PROBE_TOOL_NAME, probe_audit_log
from app.repositories.approvals import (
    APPROVAL_PROBE_TOOL_NAME,
    probe_approvals_table,
)
from app.services.tools.registry import tool_manager
from app.services.tools.write_activation import configure_write_access

client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)


def test_probe_audit_log_leaves_no_trace():
    assert probe_audit_log() is True

    with engine.begin() as conn:
        count = conn.execute(
            text("SELECT COUNT(*) FROM action_logs WHERE tool_name = :name"),
            {"name": AUDIT_PROBE_TOOL_NAME},
        ).scalar()

    assert count == 0


def test_probe_approvals_table_leaves_no_trace():
    assert probe_approvals_table() is True

    with engine.begin() as conn:
        count = conn.execute(
            text("SELECT COUNT(*) FROM tool_approvals WHERE tool_name = :name"),
            {"name": APPROVAL_PROBE_TOOL_NAME},
        ).scalar()

    assert count == 0


def test_write_activation_and_approved_write(tmp_path, monkeypatch):
    allowed = tmp_path / "workspace"
    allowed.mkdir()
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    try:
        status = configure_write_access(tool_manager, requested=True)

        assert status["enabled"] is True
        assert status["checks"] == {
            "audit_configured": True,
            "permission_policy": True,
            "audit_writable": True,
            "approvals_writable": True,
        }
        assert tool_manager.allow_write is True

        config = client.get("/tools/config")
        assert config.status_code == 200
        assert config.json()["allow_write"] is True
        assert config.json()["write_activation"]["enabled"] is True

        # Demande d'écriture puis approbation.
        requested = client.post(
            "/actions/request",
            json={
                "tool_name": "create_folder",
                "arguments": {"path": "activation_test"},
                "reason": "test activation",
            },
        )
        assert requested.status_code == 201
        action_id = requested.json()["id"]

        approved = client.post(f"/actions/{action_id}/approve")
        assert approved.status_code == 200
        assert approved.json()["action"]["status"] == "executed"
        assert (allowed / "activation_test").is_dir()

        # L'exécution directe reste refusée malgré allow_write=True.
        direct = client.post(
            "/tools/create_folder/execute",
            json={"arguments": {"path": "direct_refuse"}, "approved": True},
        )
        assert direct.status_code == 403
        assert not (allowed / "direct_refuse").exists()
    finally:
        configure_write_access(tool_manager, requested=False)
        assert tool_manager.allow_write is False
