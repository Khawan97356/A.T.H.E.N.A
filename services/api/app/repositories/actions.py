"""Repository PostgreSQL pour les actions en attente et le journal d'audit."""

import json
import logging

from sqlalchemy import text

from app.database.connection import engine

logger = logging.getLogger(__name__)


def _to_json(value: dict | list | None) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _serialize_row(row: dict) -> dict:
    item = dict(row)
    for field in ("created_at", "decided_at", "executed_at"):
        if field in item and item[field] is not None:
            if hasattr(item[field], "isoformat"):
                item[field] = item[field].isoformat()
    return item


def create_pending_action(
    tool_name: str,
    permission: str,
    arguments: dict | None = None,
    reason: str = "",
    source: str = "chat",
) -> dict:
    """Crée une demande d'action en attente de validation utilisateur."""

    payload = arguments if isinstance(arguments, dict) else {}

    with engine.begin() as conn:
        row = conn.execute(
            text("""
                INSERT INTO pending_actions (
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status
                )
                VALUES (
                    :tool_name,
                    :permission,
                    CAST(:arguments AS jsonb),
                    :reason,
                    :source,
                    'pending'
                )
                RETURNING
                    id,
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status,
                    result,
                    error,
                    created_at,
                    decided_at,
                    executed_at
            """),
            {
                "tool_name": tool_name,
                "permission": permission,
                "arguments": _to_json(payload),
                "reason": reason,
                "source": source,
            },
        ).mappings().one()

    return _serialize_row(row)


def list_pending_actions(
    status: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """Liste les actions en attente (ou filtrées par statut)."""

    bounded_limit = max(1, min(int(limit), 200))

    if status:
        query = text("""
            SELECT
                id,
                tool_name,
                permission,
                arguments,
                reason,
                source,
                status,
                result,
                error,
                created_at,
                decided_at,
                executed_at
            FROM pending_actions
            WHERE status = :status
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)
        params = {"status": status, "limit": bounded_limit}
    else:
        query = text("""
            SELECT
                id,
                tool_name,
                permission,
                arguments,
                reason,
                source,
                status,
                result,
                error,
                created_at,
                decided_at,
                executed_at
            FROM pending_actions
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)
        params = {"limit": bounded_limit}

    with engine.connect() as conn:
        rows = conn.execute(query, params).mappings().all()

    return [_serialize_row(row) for row in rows]


def get_pending_action(action_id: int) -> dict | None:
    """Récupère une action en attente par son identifiant."""

    with engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT
                    id,
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status,
                    result,
                    error,
                    created_at,
                    decided_at,
                    executed_at
                FROM pending_actions
                WHERE id = :action_id
            """),
            {"action_id": action_id},
        ).mappings().first()

    if row is None:
        return None

    return _serialize_row(row)


def claim_pending_action(action_id: int) -> dict | None:
    """Passe atomiquement une action pending -> approved."""

    with engine.begin() as conn:
        row = conn.execute(
            text("""
                UPDATE pending_actions
                SET
                    status = 'approved',
                    decided_at = NOW()
                WHERE id = :action_id
                  AND status = 'pending'
                RETURNING
                    id,
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status,
                    result,
                    error,
                    created_at,
                    decided_at,
                    executed_at
            """),
            {"action_id": action_id},
        ).mappings().first()

    if row is None:
        return None

    return _serialize_row(row)


def reject_pending_action(action_id: int, reason: str = "") -> dict | None:
    """Passe une action pending -> rejected."""

    with engine.begin() as conn:
        row = conn.execute(
            text("""
                UPDATE pending_actions
                SET
                    status = 'rejected',
                    error = COALESCE(NULLIF(:reason, ''), error),
                    decided_at = NOW()
                WHERE id = :action_id
                  AND status = 'pending'
                RETURNING
                    id,
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status,
                    result,
                    error,
                    created_at,
                    decided_at,
                    executed_at
            """),
            {"action_id": action_id, "reason": reason},
        ).mappings().first()

    if row is None:
        return None

    return _serialize_row(row)


def finalize_pending_action(
    action_id: int,
    status: str,
    result: dict | None = None,
    error: str | None = None,
) -> dict | None:
    """Enregistre le résultat final (executed / failed) d'une action approuvée."""

    if status not in ("executed", "failed"):
        raise ValueError("Statut final invalide.")

    with engine.begin() as conn:
        row = conn.execute(
            text("""
                UPDATE pending_actions
                SET
                    status = :status,
                    result = CAST(:result AS jsonb),
                    error = :error,
                    executed_at = NOW()
                WHERE id = :action_id
                RETURNING
                    id,
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    status,
                    result,
                    error,
                    created_at,
                    decided_at,
                    executed_at
            """),
            {
                "action_id": action_id,
                "status": status,
                "result": _to_json(result),
                "error": error,
            },
        ).mappings().first()

    if row is None:
        return None

    return _serialize_row(row)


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
