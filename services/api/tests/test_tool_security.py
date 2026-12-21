import pytest

from app.services.tools.base import (
    BaseTool,
    PermissionLevel,
)

from app.services.tools.manager import ToolManager


class WriteTool(BaseTool):

    @property
    def name(self) -> str:
        return "test_write"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.WRITE

    def execute(self, **kwargs) -> dict:
        raise AssertionError(
            "Cet outil ne doit jamais être exécuté."
        )


def test_write_blocked_even_with_approval():
    manager = ToolManager()
    manager.register(WriteTool())

    with pytest.raises(PermissionError):
        manager.execute(
            "test_write",
            approved=True,
        )