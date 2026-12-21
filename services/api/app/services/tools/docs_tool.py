"""Outil de recherche dans la documentation locale d'ATHENA."""

from app.services.agents.search_agent import SearchAgent
from app.services.tools.base import BaseTool, PermissionLevel


class DocsSearchTool(BaseTool):

    def __init__(self, search_agent: SearchAgent | None = None):
        self._search_agent = search_agent or SearchAgent()

    @property
    def name(self) -> str:
        return "search_docs"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Recherche des informations par mots-clés dans la documentation "
            "locale du projet ATHENA (docs/*.md et README.md)."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Termes à rechercher dans la documentation.",
                },
            },
            "required": ["query"],
        }

    def execute(self, query: str = "", **kwargs) -> dict:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Le paramètre query est requis.")

        result = self._search_agent.execute(query)

        return {
            "success": True,
            **result,
        }
