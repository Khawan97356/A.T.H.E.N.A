"""Agent mémoire : relit les souvenirs PostgreSQL utiles à une demande."""

from app.services.agents.base import BaseAgent
from app.services.memory import DEFAULT_MEMORY_LIMIT, get_memories


class MemoryAgent(BaseAgent):
    name = "memory_agent"
    description = "Relit les souvenirs enregistrés en base (PostgreSQL)."

    def execute(
        self,
        query: str,
        limit: int = DEFAULT_MEMORY_LIMIT,
    ) -> dict:
        rows = get_memories(limit=limit)

        term = (query or "").strip().lower()

        memories = [
            {
                "key": key,
                "value": value,
            }
            for key, value in rows
            if not term
            or term in key.lower()
            or term in str(value).lower()
        ]

        return {
            "memories": memories,
        }
