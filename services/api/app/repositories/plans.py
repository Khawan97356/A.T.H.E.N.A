"""Repository PostgreSQL des plans ATHENA."""

from sqlalchemy import text

from app.database.connection import engine


def create_plan(goal: str, steps: list[str]) -> int:
    """Enregistre un plan et ses étapes dans une transaction."""

    with engine.begin() as conn:
        plan_id = conn.execute(
            text("""
                INSERT INTO plans (goal)
                VALUES (:goal)
                RETURNING id
            """),
            {"goal": goal},
        ).scalar_one()

        for position, description in enumerate(steps, start=1):
            conn.execute(
                text("""
                    INSERT INTO plan_steps (
                        plan_id,
                        position,
                        description
                    )
                    VALUES (
                        :plan_id,
                        :position,
                        :description
                    )
                """),
                {
                    "plan_id": plan_id,
                    "position": position,
                    "description": description,
                },
            )

    return plan_id


def get_plans() -> list[dict]:
    """Liste les plans du plus récent au plus ancien."""

    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT
                    id,
                    goal,
                    status,
                    created_at
                FROM plans
                ORDER BY created_at DESC, id DESC
            """)
        ).mappings().all()

    return [dict(row) for row in rows]


def get_plan(plan_id: int) -> dict | None:
    """Récupère un plan avec ses étapes."""

    with engine.connect() as conn:
        plan = conn.execute(
            text("""
                SELECT id, goal, status, created_at
                FROM plans
                WHERE id = :plan_id
            """),
            {"plan_id": plan_id},
        ).mappings().first()

        if plan is None:
            return None

        steps = conn.execute(
            text("""
                SELECT
                    id,
                    position,
                    description,
                    completed
                FROM plan_steps
                WHERE plan_id = :plan_id
                ORDER BY position
            """),
            {"plan_id": plan_id},
        ).mappings().all()

    return {
        **dict(plan),
        "steps": [dict(step) for step in steps],
    }


def update_step(
    plan_id: int,
    step_id: int,
    completed: bool,
) -> bool:
    """
    Met à jour une étape et recalcule
    automatiquement le statut du plan.
    """

    with engine.begin() as conn:

        # Verrouiller le plan pendant la modification.
        plan = conn.execute(
            text("""
                SELECT id, status
                FROM plans
                WHERE id = :plan_id
                FOR UPDATE
            """),
            {"plan_id": plan_id},
        ).mappings().first()

        if plan is None:
            return False

        # Ne pas modifier un plan annulé.
        if plan["status"] == "cancelled":
            return False

        # Modifier l'étape.
        result = conn.execute(
            text("""
                UPDATE plan_steps
                SET completed = :completed
                WHERE id = :step_id
                  AND plan_id = :plan_id
            """),
            {
                "plan_id": plan_id,
                "step_id": step_id,
                "completed": completed,
            },
        )

        if result.rowcount == 0:
            return False

        # Calculer la progression.
        counts = conn.execute(
            text("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (
                        WHERE completed = TRUE
                    ) AS finished
                FROM plan_steps
                WHERE plan_id = :plan_id
            """),
            {"plan_id": plan_id},
        ).mappings().one()

        # Un plan sans étapes ne peut pas être terminé.
        is_completed = (
            counts["total"] > 0
            and counts["total"] == counts["finished"]
        )

        new_status = (
            "completed" if is_completed else "active"
        )

        # Mettre à jour le statut global.
        conn.execute(
            text("""
                UPDATE plans
                SET
                    status = :status,
                    updated_at = NOW()
                WHERE id = :plan_id
            """),
            {
                "plan_id": plan_id,
                "status": new_status,
            },
        )

    return True


def delete_plan(plan_id: int) -> bool:
    """Supprime un plan et ses étapes."""

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                DELETE FROM plans
                WHERE id = :plan_id
            """),
            {"plan_id": plan_id},
        )

    return result.rowcount > 0