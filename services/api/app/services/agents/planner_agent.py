class PlannerAgent:

    @property
    def name(self):
        return "planner_agent"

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