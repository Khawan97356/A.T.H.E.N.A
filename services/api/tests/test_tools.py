import pytest

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.manager import ToolManager
from app.services.tools.system import SystemTool


class SensitiveTool(BaseTool):

    @property
    def name(self) -> str:
        return "sensitive_test"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.SENSITIVE

    def execute(self, **kwargs) -> dict:
        return {"success": True}


def test_system_tool():
    manager = ToolManager()
    manager.register(SystemTool())

    result = manager.execute("system_info")

    assert result["success"] is True


def test_unknown_tool():
    manager = ToolManager()

    with pytest.raises(ValueError):
        manager.execute("unknown_tool")


def test_sensitive_tool_denied():
    manager = ToolManager()
    manager.register(SensitiveTool())

    result = manager.execute("sensitive_test")

    assert result["success"] is False
    assert result["error"] == "Permission refusée"
