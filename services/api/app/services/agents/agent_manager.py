from app.services.agents.memory_agent import (
    MemoryAgent,
)

from app.services.agents.agent_manager import (
    AgentManager,
)

from app.services.agents.planner_agent import (
    PlannerAgent,
)

from app.services.agents.search_agent import (
    SearchAgent,
)

self.planner_agent = PlannerAgent()

class AgentManager:

    def __init__(self):
        self.memory_agent = MemoryAgent()
        self.planner_agent = PlannerAgent()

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