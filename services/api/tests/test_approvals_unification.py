"""Tests unitaires de l'unification actions -> tool_approvals."""

from unittest.mock import MagicMock

from app.repositories import actions, approvals


def test_actions_repository_delegates_to_approvals(monkeypatch):
    calls = []

    monkeypatch.setattr(
        approvals,
        "create_approval",
        lambda **kwargs: calls.append(("create", kwargs)) or {"id": 1, "status": "pending"},
    )
    monkeypatch.setattr(
        approvals,
        "list_approvals",
        lambda status=None, limit=50: calls.append(("list", status, limit)) or [],
    )
    monkeypatch.setattr(
        approvals,
        "get_approval",
        lambda approval_id: calls.append(("get", approval_id)) or {"id": approval_id},
    )
    monkeypatch.setattr(
        approvals,
        "claim_pending_for_execution",
        lambda approval_id, decided_by=None: (
            calls.append(("claim", approval_id, decided_by))
            or {"id": approval_id, "status": "executing"}
        ),
    )
    monkeypatch.setattr(
        approvals,
        "reject_action",
        lambda approval_id, reason="", decided_by=None: (
            calls.append(("reject", approval_id, reason, decided_by))
            or {"id": approval_id, "status": "rejected"}
        ),
    )
    monkeypatch.setattr(
        approvals,
        "finish_action",
        lambda approval_id, success, result=None, error=None: (
            calls.append(("finish", approval_id, success, result, error))
            or {"id": approval_id, "status": "executed" if success else "failed"}
        ),
    )

    actions.create_pending_action(
        tool_name="create_folder",
        permission="write",
        arguments={"path": "notes"},
        reason="test",
        source="chat",
        requested_by="user-1",
    )
    actions.list_pending_actions(status="pending", limit=10)
    actions.get_pending_action(1)
    actions.claim_pending_action(1, decided_by="user-1")
    actions.finalize_pending_action(1, status="executed", result={"success": True})
    actions.reject_pending_action(2, reason="refus", decided_by="user-1")

    assert calls == [
        (
            "create",
            {
                "tool_name": "create_folder",
                "arguments": {"path": "notes"},
                "permission": "write",
                "reason": "test",
                "source": "chat",
                "requested_by": "user-1",
            },
        ),
        ("list", "pending", 10),
        ("get", 1),
        ("claim", 1, "user-1"),
        ("finish", 1, True, {"success": True}, None),
        ("reject", 2, "refus", "user-1"),
    ]


def test_log_action_sets_approval_id_and_pending_action_id(monkeypatch):
    conn = MagicMock()
    engine = MagicMock()
    engine.begin.return_value.__enter__.return_value = conn
    conn.execute.return_value.mappings.return_value.one.return_value = {
        "id": 10,
        "tool_name": "create_folder",
        "permission": "write",
        "arguments": {},
        "approved": True,
        "status": "executed",
        "source": "approved_action",
        "pending_action_id": 7,
        "approval_id": 7,
        "result": {"success": True},
        "error": None,
        "created_at": None,
    }
    monkeypatch.setattr(actions, "engine", engine)

    row = actions.log_action(
        tool_name="create_folder",
        permission="write",
        arguments={},
        approved=True,
        status="executed",
        source="approved_action",
        pending_action_id=7,
        result={"success": True},
    )

    assert row is not None
    assert row["approval_id"] == 7
    assert row["pending_action_id"] == 7
    params = conn.execute.call_args.args[1]
    assert params["approval_id"] == 7
    assert params["pending_action_id"] == 7


def test_list_approvals_rejects_unknown_status():
    try:
        approvals.list_approvals(status="invalid")
    except ValueError as error:
        assert "Statut invalide" in str(error)
    else:
        raise AssertionError("ValueError attendue pour un statut inconnu")
