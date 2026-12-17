from app.services.agents.base import BaseAgent


class SearchAgent(BaseAgent):
    name = "search_agent"
    description = "Recherche web et documentation (pas encore branché)."

    def execute(
        self,
        query: str,
    ) -> dict:
        return {
            "results": [],
        }
