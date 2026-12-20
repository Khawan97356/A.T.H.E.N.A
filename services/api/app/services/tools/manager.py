"""Gestionnaire des outils ATHENA."""

import logging

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.permissions import PermissionManager

logger = logging.getLogger(__name__)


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

    def get(self, name: str) -> BaseTool | None:
        return self.tools.get(name)

    def list_tools(self) -> list[str]:
        return list(self.tools.keys())

    def describe_tools(self) -> list[dict]:
        return [
            tool.describe()
            for tool in self.tools.values()
        ]

    def get_ollama_schemas(
        self,
        allowed_permissions: tuple[PermissionLevel, ...] | None = None,
    ) -> list[dict]:
        schemas = []

        for tool in self.tools.values():
            if (
                allowed_permissions is not None
                and tool.permission not in allowed_permissions
            ):
                continue

            schemas.append(tool.to_ollama_schema())

        return schemas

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
            logger.warning(
                "Exécution refusée pour l'outil %s (permission=%s)",
                name,
                tool.permission.value,
            )
            return {
                "success": False,
                "error": "Permission refusée",
            }

        logger.info("Exécution de l'outil %s", name)
        return tool.execute(**kwargs)