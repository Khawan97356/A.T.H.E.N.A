from app.services.tools.registry import tool_manager


def test_system_tool_registered():
    assert "system_info" in tool_manager.list_tools()


def test_system_tool_execution():
    result = tool_manager.execute("system_info")

    assert result["success"] is True
    assert "system" in result
    assert "disk_free_gb" in result


def test_unknown_tool_rejected():
    try:
        tool_manager.execute("unknown_tool")

    except ValueError:
        return

    raise AssertionError(
        "Un outil inconnu ne doit pas être exécuté."
    )