import pytest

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
    service = ApprovalService()

    with pytest.raises(ValueError):
        service.request_approval(
            tool_name="unknown_tool",
            arguments={},
        )