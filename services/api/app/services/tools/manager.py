"""Gestionnaire des outils ATHENA."""

from app.services.tools.base import BaseTool
from app.services.tools.permissions import PermissionManager


class ToolManager:

    def __init__(self):
        self.tools: dict[str, BaseTool] = {}
        self.permissions = PermissionManager()

    def register(self, tool: BaseTool):
        if tool.name in self.tools:
            raise ValueError(
                f"Outil déjà enregistré : {tool.name}"
            )

        self.tools[tool.name] = tool

    def list_tools(self) -> list[str]:
        return list(self.tools.keys())

    def execute(
        self,
        name: str,
        approved: bool = False,
        **kwargs,
    ) -> dict:

        tool = self.tools.get(name)

        if tool is None:
            raise ValueError(
                f"Outil inconnu : {name}"
            )

        if not self.permissions.is_allowed(
            tool.permission,
            approved,
        ):
            return {
                "success": False,
                "error": "Permission refusée",
            }

        return tool.execute(**kwargs)