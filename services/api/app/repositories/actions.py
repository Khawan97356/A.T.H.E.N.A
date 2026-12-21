"""Adaptateur unifié des actions en attente (délègue à tool_approvals) et journal d'audit."""

import json
import logging
from uuid import UUID

from sqlalchemy import text

from app.database.connection import engine
from app.repositories import approvals

logger = logging.getLogger(__name__)


def _to_json(value: dict | list | None) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _serialize_row(row: dict) -> dict:
    item = dict(row)
    for field in ("created_at", "expires_at", "decided_at", "executed_at"):
        value = item.get(field)
        if value is not None and hasattr(value, "isoformat"):
            item[field] = value.isoformat()
    return item


def create_pending_action(
    tool_name: str,
    permission: str,
    arguments: dict | None = None,
    reason: str = "",
    source: str = "chat",
    requested_by: UUID | str | None = None,
) -> dict:
    """Crée une demande d'action dans la table unifiée tool_approvals."""
    return approvals.create_approval(
        tool_name=tool_name,
        arguments=arguments,
        permission=permission,
        reason=reason,
        source=source,
        requested_by=requested_by,
    )


def list_pending_actions(
    status: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """Liste les demandes depuis la table unifiée tool_approvals."""
    return approvals.list_approvals(status=status, limit=limit)


def get_pending_action(action_id: int) -> dict | None:
    """Récupère une demande depuis la table unifiée tool_approvals."""
    return approvals.get_approval(action_id)


def claim_pending_action(
    action_id: int,
    decided_by: UUID | str | None = None,
) -> dict | None:
    """Passe atomiquement une demande pending -> executing (expiration vérifiée)."""
    return approvals.claim_pending_for_execution(
        action_id,
        decided_by=decided_by,
    )


def reject_pending_action(
    action_id: int,
    reason: str = "",
    decided_by: UUID | str | None = None,
) -> dict | None:
    """Passe atomiquement une demande pending -> rejected (expiration vérifiée)."""
    return approvals.reject_action(
        action_id,
        reason=reason,
        decided_by=decided_by,
    )


def finalize_pending_action(
    action_id: int,
    status: str,
    result: dict | None = None,
    error: str | None = None,
) -> dict | None:
    """Enregistre le résultat final (executed / failed) d'une action réservée."""
    if status not in ("executed", "failed"):
        raise ValueError("Statut final invalide.")

    return approvals.finish_action(
        action_id,
        success=(status == "executed"),
        result=result,
        error=error,
    )


def log_action(
    tool_name: str,
    permission: str,
    arguments: dict | None,
    approved: bool,
    status: str,
    source: str = "api",
    pending_action_id: int | None = None,
    result: dict | None = None,
    error: str | None = None,
) -> dict | None:
    """Enregistre une entrée dans action_logs sans jamais bloquer en cas de panne DB."""

    payload = arguments if isinstance(arguments, dict) else {}

    try:
        with engine.begin() as conn:
            row = conn.execute(
                text("""
                    INSERT INTO action_logs (
                        tool_name,
                        permission,
                        arguments,
                        approved,
                        status,
                        source,
                        pending_action_id,
                        approval_id,
                        result,
                        error
                    )
                    VALUES (
                        :tool_name,
                        :permission,
                        CAST(:arguments AS jsonb),
                        :approved,
                        :status,
                        :source,
                        :pending_action_id,
                        :approval_id,
                        CAST(:result AS jsonb),
                        :error
                    )
                    RETURNING
                        id,
                        tool_name,
                        permission,
                        arguments,
                        approved,
                        status,
                        source,
                        pending_action_id,
                        approval_id,
                        result,
                        error,
                        created_at
                """),
                {
                    "tool_name": tool_name,
                    "permission": permission,
                    "arguments": _to_json(payload),
                    "approved": approved,
                    "status": status,
                    "source": source,
                    "pending_action_id": pending_action_id,
                    "approval_id": pending_action_id,
                    "result": _to_json(result),
                    "error": error,
                },
            ).mappings().one()

        return _serialize_row(row)
    except Exception:
        logger.warning(
            "Impossible d'enregistrer l'action %s dans action_logs",
            tool_name,
            exc_info=True,
        )
        return None


AUDIT_PROBE_TOOL_NAME = "__audit_probe__"


def probe_audit_log() -> bool:
    """Sonde l'audit : écrit puis supprime une entrée neutre dans action_logs.

    Retourne False si la table est indisponible ; aucune trace n'est laissée.
    """

    try:
        with engine.begin() as conn:
            probe_id = conn.execute(
                text("""
                    INSERT INTO action_logs (
                        tool_name,
                        permission,
                        arguments,
                        approved,
                        status,
                        source
                    )
                    VALUES (
                        :tool_name,
                        'read',
                        CAST('{}' AS jsonb),
                        FALSE,
                        'executed',
                        'audit_probe'
                    )
                    RETURNING id
                """),
                {"tool_name": AUDIT_PROBE_TOOL_NAME},
            ).scalar_one()
            conn.execute(
                text("DELETE FROM action_logs WHERE id = :id"),
                {"id": probe_id},
            )
        return True
    except Exception:
        logger.warning("Sonde d'audit : action_logs indisponible", exc_info=True)
        return False


def list_action_logs(
    limit: int = 50,
    tool_name: str | None = None,
    status: str | None = None,
) -> list[dict]:
    """Liste le journal des actions d'ATHENA, du plus récent au plus ancien."""

    bounded_limit = max(1, min(int(limit), 200))
    clauses = []
    params: dict = {"limit": bounded_limit}

    if tool_name:
        clauses.append("tool_name = :tool_name")
        params["tool_name"] = tool_name

    if status:
        clauses.append("status = :status")
        params["status"] = status

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with engine.connect() as conn:
        rows = conn.execute(
            text(f"""
                SELECT
                    id,
                    tool_name,
                    permission,
                    arguments,
                    approved,
                    status,
                    source,
                    pending_action_id,
                    approval_id,
                    result,
                    error,
                    created_at
                FROM action_logs
                {where_sql}
                ORDER BY created_at DESC, id DESC
                LIMIT :limit
            """),
            params,
        ).mappings().all()

    return [_serialize_row(row) for row in rows]
