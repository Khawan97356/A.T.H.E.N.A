"""Tests unitaires de l'activation contrôlée des écritures."""

import pytest

from app.services.tools import write_activation as wa
from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.manager import ToolManager


class WriteDummy(BaseTool):

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls = 0

    @property
    def name(self) -> str:
        return "write_dummy"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    def execute(self, **kwargs) -> dict:
        self.calls += 1
        if self.fail:
            return {"success": False, "error": "boom"}
        return {"success": True, **kwargs}


def _manager(audit_logger=lambda **entry: None, allow_write=False):
    manager = ToolManager(audit_logger=audit_logger, allow_write=allow_write)
    manager.register(WriteDummy())
    return manager


@pytest.mark.parametrize("value", ["1", "true", "TRUE", " yes ", "on"])
def test_is_write_requested_accepts_truthy_values(monkeypatch, value):
    monkeypatch.setenv("ATHENA_ALLOW_WRITE", value)
    assert wa.is_write_requested() is True


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off"])
def test_is_write_requested_defaults_to_false(monkeypatch, value):
    monkeypatch.setenv("ATHENA_ALLOW_WRITE", value)
    assert wa.is_write_requested() is False


def test_absent_env_is_disabled():
    status = wa.configure_write_access(
        _manager(),
        requested=False,
        audit_probe=lambda: pytest.fail("sonde audit appelée sans demande"),
        approvals_probe=lambda: pytest.fail("sonde approbations appelée sans demande"),
    )

    assert status == {"requested": False, "enabled": False, "checks": {}}


def test_writes_enabled_when_all_checks_pass():
    manager = _manager()

    status = wa.configure_write_access(
        manager,
        requested=True,
        audit_probe=lambda: True,
        approvals_probe=lambda: True,
    )

    assert manager.allow_write is True
    assert status["requested"] is True
    assert status["enabled"] is True
    assert status["checks"] == {
        "audit_configured": True,
        "permission_policy": True,
        "audit_writable": True,
        "approvals_writable": True,
    }


def test_writes_disabled_when_audit_probe_fails():
    manager = _manager()

    status = wa.configure_write_access(
        manager,
        requested=True,
        audit_probe=lambda: False,
        approvals_probe=lambda: True,
    )

    assert manager.allow_write is False
    assert status["enabled"] is False
    assert status["checks"]["audit_writable"] is False


def test_writes_disabled_when_approvals_probe_fails():
    manager = _manager()

    status = wa.configure_write_access(
        manager,
        requested=True,
        audit_probe=lambda: True,
        approvals_probe=lambda: False,
    )

    assert manager.allow_write is False
    assert status["enabled"] is False
    assert status["checks"]["approvals_writable"] is False


def test_writes_disabled_without_audit_logger():
    manager = _manager(audit_logger=None)

    status = wa.configure_write_access(
        manager,
        requested=True,
        audit_probe=lambda: pytest.fail("sonde audit appelée sans journal"),
        approvals_probe=lambda: True,
    )

    assert manager.allow_write is False
    assert status["checks"]["audit_configured"] is False
    assert status["checks"]["audit_writable"] is False


def test_direct_write_denied_even_when_approved_and_allow_write():
    records = []
    manager = _manager(audit_logger=lambda **entry: records.append(entry), allow_write=True)

    with pytest.raises(PermissionError, match="approbation requise"):
        manager.execute("write_dummy", approved=True, path="x")

    assert manager.tools["write_dummy"].calls == 0
    assert records[-1]["status"] == "denied"


def test_write_denied_when_source_is_not_approval_chain():
    records = []
    manager = _manager(audit_logger=lambda **entry: records.append(entry), allow_write=True)

    with pytest.raises(PermissionError):
        manager.execute(
            "write_dummy",
            approved=True,
            source="chat",
            pending_action_id=12,
        )

    assert manager.tools["write_dummy"].calls == 0
    assert records[-1]["status"] == "denied"


def test_write_allowed_through_approval_chain():
    records = []
    manager = _manager(audit_logger=lambda **entry: records.append(entry), allow_write=True)

    result = manager.execute(
        "write_dummy",
        approved=True,
        source="approved_action",
        pending_action_id=7,
        path="notes",
    )

    assert result["success"] is True
    assert manager.tools["write_dummy"].calls == 1
    assert records[-1]["status"] == "executed"
    assert records[-1]["pending_action_id"] == 7


def test_write_denied_without_audit_logger_even_if_allow_write():
    manager = _manager(audit_logger=None, allow_write=True)

    with pytest.raises(PermissionError, match="audit"):
        manager.execute(
            "write_dummy",
            approved=True,
            source="approved_action",
            pending_action_id=7,
        )

    assert manager.tools["write_dummy"].calls == 0


def test_write_reported_as_failed_when_audit_write_fails():
    def broken_audit(**entry):
        raise RuntimeError("base indisponible")

    manager = ToolManager(audit_logger=broken_audit, allow_write=True)
    manager.register(WriteDummy())

    result = manager.execute(
        "write_dummy",
        approved=True,
        source="approved_action",
        pending_action_id=7,
    )

    assert manager.tools["write_dummy"].calls == 1
    assert result["success"] is False
    assert result["executed_without_audit"] is True
    assert "audit" in result["error"]
