"""Repository canonique des approbations d'outils ATHENA (table tool_approvals)."""

import json
import logging
from uuid import UUID

from sqlalchemy import text

from app.database.connection import engine

logger = logging.getLogger(__name__)

APPROVAL_PROBE_TOOL_NAME = "__approval_probe__"

VALID_APPROVAL_STATUSES = frozenset({
    "pending",
    "approved",
    "rejected",
    "executing",
    "executed",
    "failed",
    "expired",
})

VALID_PERMISSIONS = frozenset({"read", "write", "sensitive"})


def _to_json(value: dict | list | None) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, allow_nan=False, default=str)


def _validate_arguments(arguments: dict | None) -> dict:
    """Valide et normalise les paramètres JSON."""

    if arguments is None:
        return {}

    if not isinstance(arguments, dict):
        raise ValueError("Les arguments doivent être un dictionnaire.")

    # Vérifie que les paramètres sont sérialisables.
    return json.loads(json.dumps(arguments, allow_nan=False))


def _serialize_row(row: dict) -> dict:
    item = dict(row)
    for field in ("created_at", "expires_at", "decided_at", "executed_at"):
        value = item.get(field)
        if value is not None and hasattr(value, "isoformat"):
            item[field] = value.isoformat()
    for field in ("requested_by", "decided_by"):
        value = item.get(field)
        if value is not None:
            item[field] = str(value)
    return item


def _actor_id(actor: UUID | str | None) -> str | None:
    if actor is None:
        return None
    return str(actor)


def create_approval(
    tool_name: str,
    arguments: dict | None = None,
    *,
    permission: str = "write",
    reason: str = "",
    source: str = "api",
    requested_by: UUID | str | None = None,
) -> dict:
    """Crée une demande d'autorisation en attente dans tool_approvals."""

    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("Nom d'outil invalide.")

    if permission not in VALID_PERMISSIONS:
        raise ValueError(f"Permission invalide : {permission}")

    normalized_args = _validate_arguments(arguments)

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                INSERT INTO tool_approvals (
                    tool_name,
                    permission,
                    arguments,
                    reason,
                    source,
                    requested_by
                )
                VALUES (
                    :tool_name,
                    :permission,
                    CAST(:arguments AS JSONB),
                    :reason,
                    :source,
                    CAST(:requested_by AS UUID)
                )
                RETURNING *
            """),
            {
                "tool_name": tool_name.strip(),
                "permission": permission,
                "arguments": _to_json(normalized_args),
                "reason": reason or "",
                "source": source or "api",
                "requested_by": _actor_id(requested_by),
            },
        )

        return _serialize_row(result.mappings().one())


def get_approval(approval_id: int) -> dict | None:
    """Récupère une autorisation par identifiant."""

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT *
                FROM tool_approvals
                WHERE id = :id
            """),
            {"id": approval_id},
        )

        row = result.mappings().first()

        return _serialize_row(row) if row else None


def get_pending_approvals(limit: int = 50) -> list[dict]:
    """Liste les demandes non expirées en attente."""

    bounded_limit = max(1, min(int(limit), 200))

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT *
                FROM tool_approvals
                WHERE status = 'pending'
                  AND expires_at > NOW()
                ORDER BY created_at ASC, id ASC
                LIMIT :limit
            """),
            {"limit": bounded_limit},
        )

        return [_serialize_row(row) for row in result.mappings()]


def list_approvals(
    status: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """Liste les demandes d'approbation (tous statuts ou filtrées par statut)."""

    bounded_limit = max(1, min(int(limit), 200))

    if status:
        if status not in VALID_APPROVAL_STATUSES:
            raise ValueError(f"Statut invalide : {status}")
        query = text("""
            SELECT *
            FROM tool_approvals
            WHERE status = :status
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)
        params: dict = {"status": status, "limit": bounded_limit}
    else:
        query = text("""
            SELECT *
            FROM tool_approvals
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
        """)
        params = {"limit": bounded_limit}

    with engine.connect() as conn:
        rows = conn.execute(query, params).mappings().all()

    return [_serialize_row(row) for row in rows]


def approve_action(
    approval_id: int,
    *,
    decided_by: UUID | str | None = None,
) -> dict | None:
    """Approuve atomiquement une demande en attente."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = 'approved',
                    decided_at = NOW(),
                    decided_by = COALESCE(CAST(:decided_by AS UUID), decided_by)
                WHERE id = :id
                  AND status = 'pending'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {"id": approval_id, "decided_by": _actor_id(decided_by)},
        )

        row = result.mappings().first()

        return _serialize_row(row) if row else None


def reject_action(
    approval_id: int,
    *,
    reason: str = "",
    decided_by: UUID | str | None = None,
) -> dict | None:
    """Refuse atomiquement une demande encore en attente."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = 'rejected',
                    error = COALESCE(NULLIF(:reason, ''), error),
                    decided_at = NOW(),
                    decided_by = COALESCE(CAST(:decided_by AS UUID), decided_by)
                WHERE id = :id
                  AND status = 'pending'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {
                "id": approval_id,
                "reason": reason or "",
                "decided_by": _actor_id(decided_by),
            },
        )

        row = result.mappings().first()

        return _serialize_row(row) if row else None


def claim_approved_action(
    approval_id: int,
) -> dict | None:
    """
    Réserve une autorisation approuvée pour une seule exécution.

    Retourne les paramètres enregistrés en base,
    et non des paramètres fournis par le modèle.
    """

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET status = 'executing'
                WHERE id = :id
                  AND status = 'approved'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {"id": approval_id},
        )

        row = result.mappings().first()

        return _serialize_row(row) if row else None


def claim_pending_for_execution(
    approval_id: int,
    *,
    decided_by: UUID | str | None = None,
) -> dict | None:
    """Passe atomiquement une demande pending -> executing (expiration vérifiée)."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = 'executing',
                    decided_at = NOW(),
                    decided_by = COALESCE(CAST(:decided_by AS UUID), decided_by)
                WHERE id = :id
                  AND status = 'pending'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {"id": approval_id, "decided_by": _actor_id(decided_by)},
        )

        row = result.mappings().first()

        return _serialize_row(row) if row else None


def finish_action(
    approval_id: int,
    success: bool,
    *,
    result: dict | None = None,
    error: str | None = None,
) -> dict | None:
    """Enregistre la fin d'une action réservée (executing -> executed | failed)."""

    new_status = "executed" if success else "failed"

    with engine.begin() as conn:
        row = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = :status,
                    result = CAST(:result AS JSONB),
                    error = :error,
                    executed_at = NOW()
                WHERE id = :id
                  AND status = 'executing'
                RETURNING *
            """),
            {
                "id": approval_id,
                "status": new_status,
                "result": _to_json(result),
                "error": error,
            },
        ).mappings().first()

        return _serialize_row(row) if row else None


def probe_approvals_table() -> bool:
    """Sonde les approbations : crée puis supprime une demande neutre.

    Retourne False si la table tool_approvals est indisponible.
    """

    try:
        approval = create_approval(
            tool_name=APPROVAL_PROBE_TOOL_NAME,
            arguments={},
            permission="write",
            source="write_probe",
        )
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM tool_approvals WHERE id = :id"),
                {"id": approval["id"]},
            )
        return True
    except Exception:
        logger.warning(
            "Sonde d'approbation : tool_approvals indisponible",
            exc_info=True,
        )
        return False


def expire_approvals() -> int:
    """Marque les demandes expirées non exécutées."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET status = 'expired'
                WHERE status IN ('pending', 'approved')
                  AND expires_at <= NOW()
            """)
        )

        return result.rowcount
