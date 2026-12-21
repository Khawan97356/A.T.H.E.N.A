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