"""Registre des agents ATHENA et point d'entrée commun."""

from app.services.agents.memory_agent import MemoryAgent
from app.services.agents.planner_agent import PlannerAgent
from app.services.agents.search_agent import SearchAgent


class AgentManager:

    def __init__(self):
        self.agents = {
            "memory_agent": MemoryAgent(),
            "planner_agent": PlannerAgent(),
            "search_agent": SearchAgent(),
        }

        self.memory_agent = self.agents["memory_agent"]
        self.planner_agent = self.agents["planner_agent"]
        self.search_agent = self.agents["search_agent"]

    def list_agents(self) -> list[dict[str, str]]:
        return [
            agent.describe()
            for agent in self.agents.values()
        ]

    def get(self, name: str):
        return self.agents.get(name)

    def gather_context(
        self,
        query: str,
    ) -> dict:

        memory_context = (
            self.memory_agent.execute(
                query
            )
        )

        return {
            "memory": memory_context,
        }

    def make_plan(
        self,
        goal: str,
    ):

        return (
            self.planner_agent.execute(
                goal
            )
        )
