"""Gestionnaire des outils ATHENA."""

import logging
from typing import Callable

from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.permissions import PermissionManager


logger = logging.getLogger(__name__)

APPROVED_WRITE_SOURCES = frozenset({
    "approved_action",
    "approval_service",
})


class ToolManager:
    """Enregistre et exécute les outils selon leurs permissions."""

    def __init__(
        self,
        audit_logger: Callable | None = None,
        allow_write: bool = False,
    ):
        self.tools: dict[str, BaseTool] = {}
        self.permissions = PermissionManager()
        self.audit_logger = audit_logger
        self.allow_write = allow_write

    def _record_audit(
        self,
        *,
        tool_name: str,
        permission: str,
        arguments: dict,
        approved: bool,
        status: str,
        source: str,
        pending_action_id: int | None,
        result: dict | None = None,
        error: str | None = None,
    ) -> bool:
        if self.audit_logger is None:
            return False

        try:
            audit_result = self.audit_logger(
                tool_name=tool_name,
                permission=permission,
                arguments=arguments,
                approved=approved,
                status=status,
                source=source,
                pending_action_id=pending_action_id,
                result=result,
                error=error,
            )

            return audit_result is not None and audit_result is not False

        except Exception:
            logger.warning(
                "Journalisation impossible pour l'outil %s",
                tool_name,
                exc_info=True,
            )
            return False

    def register(self, tool: BaseTool):
        if tool.name in self.tools:
            raise ValueError(
                f"Outil déjà enregistré : {tool.name}"
            )

        self.tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self.tools.get(name)

    def list_tools(self) -> list[str]:
        return list(self.tools.keys())

    def describe_tools(self) -> list[dict]:
        return [
            tool.describe()
            for tool in self.tools.values()
        ]

    def get_ollama_schemas(
        self,
        allowed_permissions: tuple[PermissionLevel, ...] | None = None,
    ) -> list[dict]:
        schemas = []

        for tool in self.tools.values():
            if (
                allowed_permissions is not None
                and tool.permission not in allowed_permissions
            ):
                continue

            schemas.append(tool.to_ollama_schema())

        return schemas

    def execute(
        self,
        name: str,
        approved: bool = False,
        source: str = "api",
        pending_action_id: int | None = None,
        **kwargs,
    ) -> dict:


        tool = self.tools.get(name)

        if tool is None:
            raise ValueError(
                f"Outil inconnu : {name}"
            )

        # SENSITIVE reste toujours bloqué.
        # WRITE exige une activation explicite.
        if tool.permission == PermissionLevel.SENSITIVE or (
            tool.permission == PermissionLevel.WRITE
            and not self.allow_write
        ):
            error_message = (
                "Actions d'écriture désactivées : "
                "audit et autorisation renforcée non validés."
            )

            self._record_audit(
                tool_name=name,
                permission=tool.permission.value,
                arguments=kwargs,
                approved=False,
                status="denied",
                source=source,
                pending_action_id=pending_action_id,
                result={
                    "success": False,
                    "error": error_message,
                },
                error=error_message,
            )

            raise PermissionError(error_message)

        # Vérification des écritures.
        if tool.permission == PermissionLevel.WRITE:

            if self.audit_logger is None:
                raise PermissionError(
                    "Écriture refusée : journal d'audit obligatoire non configuré."
                )

            if (
                pending_action_id is None
                or source not in APPROVED_WRITE_SOURCES
            ):
                error_message = (
                    "Écriture refusée : approbation requise "
                    "(chaîne d'approbation)."
                )

                self._record_audit(
                    tool_name=name,
                    permission=tool.permission.value,
                    arguments=kwargs,
                    approved=False,
                    status="denied",
                    source=source,
                    pending_action_id=pending_action_id,
                    result={
                        "success": False,
                        "error": error_message,
                    },
                    error=error_message,
                )

                raise PermissionError(error_message)

        # Vérification des permissions.
        if not self.permissions.is_allowed(
            tool.permission,
            approved,
        ):
            logger.warning(
                "Exécution refusée pour l'outil %s (permission=%s)",
                name,
                tool.permission.value,
            )

            result = {
                "success": False,
                "error": "Permission refusée",
            }

            self._record_audit(
                tool_name=name,
                permission=tool.permission.value,
                arguments=kwargs,
                approved=approved,
                status="denied",
                source=source,
                pending_action_id=pending_action_id,
                result=result,
                error="Permission refusée",
            )

            return result

        # Audit obligatoire AVANT toute écriture.
        if tool.permission == PermissionLevel.WRITE:

            audit_ok = self._record_audit(
                tool_name=name,
                permission=tool.permission.value,
                arguments=kwargs,
                approved=approved,
                status="pending",
                source=source,
                pending_action_id=pending_action_id,
            )

            if not audit_ok:
                raise PermissionError(
                    "Écriture refusée : audit préalable indisponible."
                )

        # Exécution de l'outil.
        logger.info("Exécution de l'outil %s", name)

        try:
            result = tool.execute(**kwargs)

        except Exception as error:
            self._record_audit(
                tool_name=name,
                permission=tool.permission.value,
                arguments=kwargs,
                approved=approved,
                status="failed",
                source=source,
                pending_action_id=pending_action_id,
                error=str(error),
            )
            raise

        # Audit après exécution.
        execution_status = (
            "executed"
            if result.get("success", False)
            else "failed"
        )

        audit_ok = self._record_audit(
            tool_name=name,
            permission=tool.permission.value,
            arguments=kwargs,
            approved=approved,
            status=execution_status,
            source=source,
            pending_action_id=pending_action_id,
            result=result,
            error=(
                result.get("error")
                if execution_status == "failed"
                else None
            ),
        )

        if tool.permission == PermissionLevel.WRITE and not audit_ok:
            logger.critical(
                "Audit manquant après exécution de l'écriture %s",
                name,
            )

            return {
                "success": False,
                "error": (
                    "Action exécutée mais non journalisée : "
                    "audit indisponible."
                ),
                "executed_without_audit": result.get(
                    "success",
                    False,
                ),
            }

        return result