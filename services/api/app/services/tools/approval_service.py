"""Service de gestion des approbations ATHENA."""

import logging
from typing import Any, Callable

from app.repositories.approvals import (
    create_approval,
    get_approval,
    get_pending_approvals,
    approve_action,
    reject_action,
    claim_approved_action,
    finish_action,
)

from app.services.tools.base import PermissionLevel
from app.services.tools.registry import tool_manager
from app.security.identity import AuthenticatedUser


logger = logging.getLogger(__name__)


class ApprovalService:
    """
    Gère les demandes d'autorisation des outils ATHENA.

    Les décisions doivent provenir d'une couche
    utilisateur authentifiée, jamais directement du LLM.
    """

    def __init__(
        self,
        manager=None,
        verify_actor: Callable[[str], bool] | None = None,
    ):
        self.manager = manager or tool_manager
        self.verify_actor = verify_actor

    def _require_trusted_actor(
        self,
        actor: AuthenticatedUser,
    ) -> None:
        """Vérifie que l'acteur est authentifié et autorisé."""

        if not isinstance(actor, AuthenticatedUser):
            raise PermissionError(
                "Utilisateur non authentifié."
            )

        if (
            self.verify_actor is None
            or not self.verify_actor(str(actor.id))
        ):
            raise PermissionError(
                "Utilisateur non autorisé."
            )

    def request_approval(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        actor: AuthenticatedUser,
    ) -> dict:
        """
        Crée une demande pour un outil enregistré.

        Cette méthode ne donne aucune autorisation
        et n'exécute aucune action.
        """
        self._require_trusted_actor(actor)

        tool = self.manager.get(tool_name)

        if tool is None:
            raise ValueError(
                f"Outil inconnu : {tool_name}"
            )

        if tool.permission == PermissionLevel.READ:
            raise ValueError(
                "Cet outil ne nécessite pas d'approbation."
            )

        if not isinstance(arguments, dict):
            raise ValueError(
                "Les arguments doivent être un dictionnaire."
            )

        approval = create_approval(
            tool_name=tool_name,
            arguments=arguments,
            permission=tool.permission.value,
            source="approval_service",
            requested_by=actor.id
        )

        logger.info(
            "Demande d'approbation créée : %s",
            approval["id"],
        )

        return approval

    def list_pending(self, actor: AuthenticatedUser) -> list[dict]:
        """Liste les demandes après vérification d'identité."""

        self._require_trusted_actor(actor)

        return get_pending_approvals()

    def get_request(
        self,
        approval_id: int,
        actor: AuthenticatedUser,
    ) -> dict | None:
        """Consulte une demande après vérification."""

        self._require_trusted_actor(actor)

        return get_approval(approval_id)

    def approve(
        self,
        approval_id: int,
        actor: AuthenticatedUser,
    ) -> dict:
        """
        Approuve une demande existante.

        Ne peut pas être appelée directement par Qwen.
        """

        self._require_trusted_actor(actor)

        approval = get_approval(approval_id)

        if approval is None:
            raise ValueError(
                "Demande d'approbation introuvable."
            )

        tool = self.manager.get(approval["tool_name"])

        if tool is None:
            raise ValueError(
                "L'outil demandé n'est plus disponible."
            )

        result = approve_action(approval_id, decided_by=actor.id)

        if result is None:
            raise ValueError(
                "Demande expirée, refusée ou déjà traitée."
            )

        logger.info(
            "Approbation %s validée",
            approval_id,
        )

        return result

    def reject(
        self,
        approval_id: int,
        actor: AuthenticatedUser,
    ) -> dict:
        """Refuse une demande après vérification d'identité."""

        self._require_trusted_actor(actor)

        result = reject_action(approval_id, decided_by=actor.id)

        if result is None:
            raise ValueError(
                "Demande expirée ou déjà traitée."
            )

        logger.info(
            "Approbation %s refusée",
            approval_id,
        )

        return result

    def execute_approved(
        self,
        approval_id: int,
        actor: AuthenticatedUser,
    ) -> dict:
        """
        Réserve et exécute une action approuvée.

        Les paramètres proviennent exclusivement
        de PostgreSQL.

        Les actions sensibles restent désactivées
        dans cette première version.
        """

        self._require_trusted_actor(actor)

        approval = get_approval(approval_id)

        if approval is None:
            raise ValueError(
                "Demande introuvable."
            )

        tool = self.manager.get(approval["tool_name"])

        if tool is None:
            raise ValueError(
                "Outil inconnu."
            )

        # Les actions sensibles nécessitent
        # une couche d'autorisation renforcée.
        if tool.permission == PermissionLevel.SENSITIVE:
            raise PermissionError(
                "Les actions sensibles sont désactivées."
            )

        # Bloquer les modifications si l'audit
        # n'est pas configuré.
        if (
            tool.permission == PermissionLevel.WRITE
            and self.manager.audit_logger is None
        ):
            raise PermissionError(
                "Journalisation obligatoire pour cette action."
            )

        # Réservation atomique.
        claimed = claim_approved_action(approval_id)

        if claimed is None:
            raise PermissionError(
                "Autorisation invalide, expirée ou déjà utilisée."
            )

        tool_name = claimed["tool_name"]
        arguments = claimed["arguments"]

        success = False
        result = None
        error_message = None

        try:
            # Les arguments sont ceux enregistrés
            # au moment de la demande.
            result = self.manager.execute(
                name=tool_name,
                approved=True,
                source="approval_service",
                pending_action_id=approval_id,
                **arguments,
            )

            success = result.get("success") is True
            if not success:
                error_message = result.get("error")

            return result

        except Exception as error:
            error_message = str(error)
            logger.exception(
                "Échec de l'action approuvée %s",
                approval_id,
            )
            raise

        finally:
            # Enregistrer le résultat final.
            try:
                finish_action(
                    approval_id=approval_id,
                    success=success,
                    result=result,
                    error=error_message,
                )
            except Exception:
                logger.critical(
                    "Impossible de finaliser l'approbation %s",
                    approval_id,
                    exc_info=True,
                )
                raise