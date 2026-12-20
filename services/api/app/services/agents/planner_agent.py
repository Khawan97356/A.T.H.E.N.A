"""Agent de planification ATHENA."""

import json
import logging
import os

from ollama import Client
from pydantic import BaseModel, Field


logger = logging.getLogger(__name__)

MODEL = os.getenv("ATHENA_CHAT_MODEL", "qwen3:8b")

client = Client(timeout=120)


class PlanResult(BaseModel):
    goal: str
    steps: list[str] = Field(min_length=1, max_length=10)


class PlannerAgent:

    @property
    def name(self) -> str:
        return "planner_agent"

    def describe(self) -> dict[str, str]:
        """Retourne les informations sur l'agent."""

        return {
            "name": self.name,
            "description": (
                "Agent de planification intelligente "
                "utilisant Qwen en local."
            ),
            "status": "available",
        }

    def execute(self, goal: str) -> dict:
        """Génère un plan personnalisé avec Qwen."""

        goal = goal.strip()

        if not goal:
            raise ValueError(
                "L'objectif ne peut pas être vide."
            )

        system_prompt = """
Tu es PlannerAgent, l'agent de planification d'ATHENA.

Ta mission :
- Analyser l'objectif de l'utilisateur.
- Le décomposer en étapes concrètes.
- Organiser les étapes dans un ordre logique.
- Proposer des actions réalisables.
- Répondre uniquement en français.
- Ne jamais inventer des informations personnelles.
- Générer entre 1 et 10 étapes pertinentes.

Retourne uniquement un JSON conforme au schéma demandé.
"""

        response = client.chat(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": goal,
                },
            ],
            format=PlanResult.model_json_schema(),
            options={
                "temperature": 0.3,
            },
        )

        try:
            data = json.loads(response.message.content)

            plan = PlanResult.model_validate(data)

            return {
                "goal": goal,
                "steps": plan.steps,
            }

        except (ValueError, TypeError) as error:
            logger.exception(
                "Impossible de valider le plan généré"
            )

            raise ValueError(
                "ATHENA n'a pas pu générer un plan valide."
            ) from error