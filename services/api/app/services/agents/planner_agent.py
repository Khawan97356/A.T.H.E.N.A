from app.services.agents.base import BaseAgent


class PlannerAgent(BaseAgent):
    name = "planner_agent"
    description = "Découpe un objectif en étapes ordonnées."

    def execute(
        self,
        goal: str,
    ) -> dict:

        steps = [
            "Analyser l'objectif",
            "Découper en tâches",
            "Prioriser les tâches",
            "Créer un plan d'action",
        ]

        return {
            "goal": goal,
            "steps": steps,
        }
