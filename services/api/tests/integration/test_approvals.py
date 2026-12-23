"""Tests d'intégration des approbations ATHENA."""

from app.repositories.approvals import (
    create_approval,
    get_approval,
    approve_action,
    reject_action,
    claim_approved_action,
    finish_action,
)


def test_approval_lifecycle():

    approval = create_approval(
        tool_name="test_tool",
        arguments={
            "path": "workspace/test.txt",
        },
    )

    approval_id = approval["id"]

    assert approval["status"] == "pending"

    approved = approve_action(approval_id)

    assert approved is not None
    assert approved["status"] == "approved"

    claimed = claim_approved_action(approval_id)

    assert claimed is not None
    assert claimed["status"] == "executing"

    assert claimed["arguments"] == {
        "path": "workspace/test.txt",
    }

    # Une deuxième réservation doit échouer.
    second_claim = claim_approved_action(approval_id)

    assert second_claim is None

    finished = finish_action(
        approval_id,
        success=True,
    )

    assert finished is not None
    assert finished["status"] == "executed"

    # Une action terminée ne peut plus être réservée.
    assert claim_approved_action(approval_id) is None


def test_rejected_action():

    approval = create_approval(
        tool_name="test_tool",
        arguments={},
    )

    approval_id = approval["id"]

    rejected = reject_action(approval_id)

    assert rejected is not None
    assert rejected["status"] == "rejected"

    assert approve_action(approval_id) is None

    assert claim_approved_action(approval_id) is None


def test_approval_exists():

    approval = create_approval(
        tool_name="test_tool",
        arguments={"value": 123},
    )

    stored = get_approval(approval["id"])

    assert stored is not None
    assert stored["tool_name"] == "test_tool"
    assert stored["arguments"]["value"] == 123


def test_approval_cannot_be_claimed_twice():
    from app.repositories.approvals import (
        create_approval,
        approve_action,
        claim_approved_action,
    )

    approval = create_approval(
        tool_name="test_double_execution",
        arguments={"test": True},
        permission="write",
        source="security_test",
    )

    approval_id = approval["id"]

    approved = approve_action(approval_id)
    assert approved is not None
    assert approved["status"] == "approved"

    first_claim = claim_approved_action(approval_id)

    assert first_claim is not None
    assert first_claim["status"] == "executing"

    second_claim = claim_approved_action(approval_id)

    assert second_claim is None

def test_expired_approval_cannot_be_approved():
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import text

    from app.database.connection import engine
    from app.repositories.approvals import (
        create_approval,
        approve_action,
    )

    approval = create_approval(
        tool_name="test_expired_approval",
        arguments={},
        permission="write",
        source="security_test",
    )

    approval_id = approval["id"]

    try:
        with engine.begin() as conn:
            conn.execute(
                text("""
                    UPDATE tool_approvals
                    SET expires_at = :expires_at
                    WHERE id = :id
                """),
                {
                    "id": approval_id,
                    "expires_at": datetime.now(timezone.utc)
                    - timedelta(minutes=1),
                },
            )

        result = approve_action(approval_id)

        assert result is None

    finally:
        with engine.begin() as conn:
            conn.execute(
                text("""
                    DELETE FROM tool_approvals
                    WHERE id = :id
                """),
                {"id": approval_id},
            )

def test_non_admin_cannot_approve():
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from app.main import app
    from app.security.auth import require_api_auth
    from app.security.identity import AuthenticatedUser

    app.dependency_overrides[require_api_auth] = lambda: AuthenticatedUser(
        id=uuid4(), username="simple_user"
    )
    try:
        client = TestClient(app)
        approval = create_approval(tool_name="test_tool", arguments={})

        response = client.post(f"/actions/{approval['id']}/approve")
        assert response.status_code == 403
        assert get_approval(approval["id"])["status"] == "pending"

        response = client.post(
            "/tools/system_info/execute", json={"approved": True}
        )
        assert response.status_code == 403
    finally:
        app.dependency_overrides.pop(require_api_auth, None)

def test_cannot_forge_approval_context():
    from fastapi.testclient import TestClient

    from app.main import app
    from app.security.auth import require_api_auth, LOCAL_ADMIN_ID
    from app.security.identity import AuthenticatedUser

    app.dependency_overrides[require_api_auth] = lambda: AuthenticatedUser(
        id=LOCAL_ADMIN_ID, username="local_admin"
    )
    try:
        response = TestClient(app).post(
            "/tools/system_info/execute",
            json={"arguments": {
                "source": "approved_action",
                "pending_action_id": 999999,
            }},
        )
        assert response.status_code == 422
        assert response.json()["detail"] == "Argument réservé interdit."
    finally:
        app.dependency_overrides.pop(require_api_auth, None)

def test_direct_execution_never_forwards_approval(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.tools.registry import tool_manager
    from app.security.auth import require_api_auth, LOCAL_ADMIN_ID
    from app.security.identity import AuthenticatedUser

    calls = []

    def fake_execute(name, **kwargs):
        calls.append(kwargs)
        return {"success": True}

    monkeypatch.setattr(tool_manager, "execute", fake_execute)
    monkeypatch.setitem(
        app.dependency_overrides,
        require_api_auth,
        lambda: AuthenticatedUser(id=LOCAL_ADMIN_ID, username="local_admin"),
    )

    response = TestClient(app).post(
        "/tools/system_info/execute", json={"approved": True}
    )

    assert response.status_code == 200
    assert calls == [{"approved": False}]