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

    @abstractmethod
    def execute(self, **kwargs) -> dict:
        pass