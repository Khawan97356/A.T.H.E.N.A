import pytest

from app.services.tools import memory_tool as memory_tool_module
from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.datetime_tool import DateTimeTool
from app.services.tools.docs_tool import DocsSearchTool
from app.services.tools.manager import ToolManager
from app.services.tools.memory_tool import MemorySearchTool
from app.services.tools.system import SystemTool

from app.services.tools.permissions import PermissionManager
from app.services.tools.base import PermissionLevel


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
    assert "disk_used_percent" in result
    assert "cpu_count" in result


def test_unknown_tool():
    manager = ToolManager()

    with pytest.raises(ValueError):
        manager.execute("unknown_tool")


def test_sensitive_tool_denied():
    manager = ToolManager()
    manager.register(SensitiveTool())

    with pytest.raises(PermissionError):
        manager.execute("sensitive_test")


def test_sensitive_tool_allowed_when_approved():
    manager = ToolManager()
    manager.register(SensitiveTool())

    with pytest.raises(PermissionError):
        manager.execute(
            "sensitive_test",
            approved=True,
        )


def test_describe_and_ollama_schemas_filter_permissions():
    manager = ToolManager()
    manager.register(SystemTool())
    manager.register(SensitiveTool())

    details = manager.describe_tools()
    assert len(details) == 2
    assert details[0]["name"] == "system_info"
    assert details[0]["permission"] == "read"

    read_schemas = manager.get_ollama_schemas(
        allowed_permissions=(PermissionLevel.READ,)
    )
    assert [s["function"]["name"] for s in read_schemas] == ["system_info"]


def test_datetime_tool():
    result = DateTimeTool().execute()

    assert result["success"] is True
    assert "iso" in result
    assert "date" in result
    assert "time" in result
    assert "weekday" in result


def test_memory_search_tool(monkeypatch):
    monkeypatch.setattr(
        memory_tool_module,
        "search_memories",
        lambda query, limit: [("location", "Kourou")],
    )
    monkeypatch.setattr(
        memory_tool_module,
        "get_memories",
        lambda limit: [("user_name", "Khawan")],
    )

    filtered = MemorySearchTool().execute(query="kourou", limit=50)
    assert filtered["success"] is True
    assert filtered["memories"] == [{"key": "location", "value": "Kourou"}]

    recent = MemorySearchTool().execute(query="")
    assert recent["memories"] == [{"key": "user_name", "value": "Khawan"}]


def test_memory_search_tool_invalid_args():
    tool = MemorySearchTool()

    with pytest.raises(ValueError):
        tool.execute(query=123)

    with pytest.raises(ValueError):
        tool.execute(query="test", limit="abc")


def test_docs_search_tool():
    tool = DocsSearchTool()

    result = tool.execute(query="qdrant")
    assert result["success"] is True
    assert len(result["results"]) > 0

    with pytest.raises(ValueError):
        tool.execute(query="   ")

def test_write_requires_approval():
    permissions = PermissionManager()

    assert permissions.is_allowed(
        PermissionLevel.WRITE
    ) is False


def test_sensitive_requires_approval():
    permissions = PermissionManager()

    assert permissions.is_allowed(
        PermissionLevel.SENSITIVE
    ) is False


def test_read_is_allowed():
    permissions = PermissionManager()

    assert permissions.is_allowed(
        PermissionLevel.READ
    ) is True


def test_unknown_permission_is_denied():
    permissions = PermissionManager()

    assert permissions.is_allowed(
        "unknown"
    ) is False