"""Repository des approbations d'outils ATHENA."""

import json
from typing import Any

from sqlalchemy import text

from app.database.connection import engine


def _validate_arguments(arguments: dict) -> dict:
    """Valide et normalise les paramètres JSON."""

    if not isinstance(arguments, dict):
        raise ValueError("Les arguments doivent être un dictionnaire.")

    # Vérifie que les paramètres sont sérialisables.
    return json.loads(
        json.dumps(arguments, allow_nan=False)
    )


def create_approval(
    tool_name: str,
    arguments: dict,
) -> dict:
    """Crée une demande d'autorisation en attente."""

    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("Nom d'outil invalide.")

    arguments = _validate_arguments(arguments)

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                INSERT INTO tool_approvals (
                    tool_name,
                    arguments
                )
                VALUES (
                    :tool_name,
                    CAST(:arguments AS JSONB)
                )
                RETURNING *
            """),
            {
                "tool_name": tool_name.strip(),
                "arguments": json.dumps(arguments),
            },
        )

        return dict(result.mappings().one())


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

        return dict(row) if row else None


def get_pending_approvals(limit: int = 50) -> list[dict]:
    """Liste les demandes non expirées en attente."""

    limit = max(1, min(limit, 100))

    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT *
                FROM tool_approvals
                WHERE status = 'pending'
                  AND expires_at > NOW()
                ORDER BY created_at ASC
                LIMIT :limit
            """),
            {"limit": limit},
        )

        return [
            dict(row)
            for row in result.mappings()
        ]


def approve_action(approval_id: int) -> dict | None:
    """Approuve atomiquement une demande en attente."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = 'approved',
                    decided_at = NOW()
                WHERE id = :id
                  AND status = 'pending'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {"id": approval_id},
        )

        row = result.mappings().first()

        return dict(row) if row else None


def reject_action(approval_id: int) -> dict | None:
    """Refuse une demande encore en attente."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = 'rejected',
                    decided_at = NOW()
                WHERE id = :id
                  AND status = 'pending'
                  AND expires_at > NOW()
                RETURNING *
            """),
            {"id": approval_id},
        )

        row = result.mappings().first()

        return dict(row) if row else None


def claim_approved_action(
    approval_id: int,
) -> dict | None:
    """
    Réserve une autorisation pour une seule exécution.

    Une demande déjà réservée ne peut pas être
    réservée une seconde fois.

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

        return dict(row) if row else None


def finish_action(
    approval_id: int,
    success: bool,
) -> dict | None:
    """Enregistre la fin d'une action réservée."""

    new_status = "executed" if success else "failed"

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE tool_approvals
                SET
                    status = :status,
                    executed_at = NOW()
                WHERE id = :id
                  AND status = 'executing'
                RETURNING *
            """),
            {
                "id": approval_id,
                "status": new_status,
            },
        )

        row = result.mappings().first()

        return dict(row) if row else None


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