"""Outil de recherche dans la mémoire structurée (PostgreSQL)."""

from app.services.memory import get_memories, search_memories
from app.services.tools.base import BaseTool, PermissionLevel


class MemorySearchTool(BaseTool):

    @property
    def name(self) -> str:
        return "search_memories"

    @property
    def permission(self) -> PermissionLevel:
        return PermissionLevel.READ

    @property
    def description(self) -> str:
        return (
            "Recherche des souvenirs structurés enregistrés dans PostgreSQL. "
            "Si query est vide, retourne les souvenirs les plus récents."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Mot-clé à rechercher dans les clés ou valeurs.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Nombre maximal de résultats (entre 1 et 20).",
                },
            },
            "required": [],
        }

    def execute(self, query: str = "", limit: int = 10, **kwargs) -> dict:
        if not isinstance(query, str):
            raise ValueError("Le paramètre query doit être une chaîne de caractères.")

        try:
            bounded_limit = max(1, min(int(limit), 20))
        except (TypeError, ValueError) as error:
            raise ValueError("Le paramètre limit doit être un entier.") from error

        cleaned = query.strip()
        rows = (
            search_memories(cleaned, limit=bounded_limit)
            if cleaned
            else get_memories(limit=bounded_limit)
        )

        return {
            "success": True,
            "query": cleaned,
            "memories": [
                {"key": key, "value": value}
                for key, value in rows
            ],
        }
