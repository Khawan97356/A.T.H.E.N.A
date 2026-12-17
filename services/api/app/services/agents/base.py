"""Contrat commun à tous les agents ATHENA."""

from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """Un agent a un nom, une description et une seule méthode d'entrée."""

    name: str = "agent"
    description: str = ""

    @abstractmethod
    def execute(self, query: str) -> dict:
        """Exécute l'agent sur une entrée et renvoie un résultat."""

    def describe(self) -> dict[str, str]:
        return {
            "name": self.name,
            "description": self.description,
            "status": "online",
        }
