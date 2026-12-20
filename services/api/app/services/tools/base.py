"""Classe de base des outils ATHENA."""

from abc import ABC, abstractmethod
from enum import Enum


class PermissionLevel(str, Enum):
    READ = "read"
    WRITE = "write"
    SENSITIVE = "sensitive"


class BaseTool(ABC):

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def permission(self) -> PermissionLevel:
        pass

    @property
    def description(self) -> str:
        return ""

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": [],
        }

    def describe(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "permission": self.permission.value,
            "parameters": self.parameters,
        }

    def to_ollama_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    def execute(self, **kwargs) -> dict:
        pass