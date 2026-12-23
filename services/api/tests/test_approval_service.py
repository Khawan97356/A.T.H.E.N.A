import pytest

from uuid import UUID
from app.security.identity import AuthenticatedUser

from app.services.tools.approval_service import (
    ApprovalService,
)


def test_unauthenticated_approval_denied():
    service = ApprovalService()

    with pytest.raises(PermissionError):
        service.approve(
            approval_id=1,
            actor="unknown",
        )


def test_unauthenticated_execution_denied():
    service = ApprovalService()

    with pytest.raises(PermissionError):
        service.execute_approved(
            approval_id=1,
            actor="unknown",
        )


def test_unknown_tool_rejected():
    actor = AuthenticatedUser(
        id=UUID("00000000-0000-0000-0000-000000000001"),
        username="Khawan",
    )

    service = ApprovalService(
        verify_actor=lambda actor_id: actor_id == str(actor.id),
    )

    with pytest.raises(ValueError, match="Outil inconnu"):
        service.request_approval(
            tool_name="unknown_tool",
            arguments={},
            actor=actor,
        )