"""Sessions de conversation : regroupement des échanges et résumé de fin."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import text

from app.database.connection import engine

MAX_TITLE_LENGTH = 80
MAX_SUMMARY_PART_LENGTH = 160
SESSION_KEY_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
EMPTY_SESSION_SUMMARY = "Session terminée sans échange enregistré."

_SESSION_COLUMNS = (
    "session_key, title, summary, message_count, "
    "started_at, updated_at, ended_at"
)


def _truncate(value: str, limit: int) -> str:
    cleaned = " ".join((value or "").split())

    if len(cleaned) <= limit:
        return cleaned

    return cleaned[: limit - 1].rstrip() + "…"


def build_session_title(first_message: str) -> str:
    """Titre court tiré du premier message de la session."""
    return _truncate(first_message, MAX_TITLE_LENGTH) or "Session sans titre"


def build_session_summary(
    exchanges: Sequence[tuple[str, str]],
) -> str:
    """Résumé déterministe de fin de session, sans appel à un modèle.

    `exchanges` contient des couples (message utilisateur, réponse ATHENA)
    dans l'ordre chronologique.
    """
    count = len(exchanges)

    if count == 0:
        return ""

    first_message = exchanges[0][0]
    last_message, last_response = exchanges[-1]
    plural = "s" if count > 1 else ""

    lines = [
        f"Résumé de la session : {count} échange{plural}.",
        f"Début : {_truncate(first_message, MAX_SUMMARY_PART_LENGTH)}",
        f"Dernière question : {_truncate(last_message, MAX_SUMMARY_PART_LENGTH)}",
        f"Dernière réponse : {_truncate(last_response, MAX_SUMMARY_PART_LENGTH)}",
    ]

    return "\n".join(lines)


def _iso(value: datetime | str | None) -> str | None:
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.isoformat()

    return value


def _row_to_session(row) -> dict:
    return {
        "session_id": row["session_key"],
        "title": row["title"],
        "summary": row["summary"],
        "message_count": row["message_count"],
        "started_at": _iso(row["started_at"]),
        "updated_at": _iso(row["updated_at"]),
        "ended_at": _iso(row["ended_at"]),
    }


def touch_session(conn, session_key: str, first_message: str) -> int:
    """Crée ou met à jour la session dans la transaction de l'échange.

    Une session terminée qui reçoit un nouveau message est rouverte :
    son résumé est effacé jusqu'à la prochaine fin de session.
    """
    result = conn.execute(
        text("""
            INSERT INTO conversation_sessions (
                session_key, title, message_count
            )
            VALUES (
                :key, :title, 1
            )
            ON CONFLICT (session_key)
            DO UPDATE SET
                title = CASE
                    WHEN conversation_sessions.title = '' THEN :title
                    ELSE conversation_sessions.title
                END,
                message_count = conversation_sessions.message_count + 1,
                summary = CASE
                    WHEN conversation_sessions.ended_at IS NOT NULL THEN ''
                    ELSE conversation_sessions.summary
                END,
                ended_at = NULL,
                updated_at = NOW()
            RETURNING id
        """),
        {
            "key": session_key,
            "title": build_session_title(first_message),
        },
    )

    return result.scalar_one()


def get_sessions(limit: int = 20) -> list[dict]:
    """Liste les sessions, de la plus récemment active à la plus ancienne."""
    with engine.begin() as conn:
        rows = conn.execute(
            text(f"""
                SELECT {_SESSION_COLUMNS}
                FROM conversation_sessions
                ORDER BY updated_at DESC
                LIMIT :limit
            """),
            {"limit": limit},
        ).mappings().all()

        return [_row_to_session(row) for row in rows]


def get_session(session_key: str) -> dict | None:
    with engine.begin() as conn:
        row = conn.execute(
            text(f"""
                SELECT {_SESSION_COLUMNS}
                FROM conversation_sessions
                WHERE session_key = :key
            """),
            {"key": session_key},
        ).mappings().first()

        return _row_to_session(row) if row is not None else None


def get_session_conversations(session_key: str) -> list[dict]:
    """Échanges d'une session, du plus ancien au plus récent."""
    with engine.begin() as conn:
        rows = conn.execute(
            text("""
                SELECT c.message, c.response, c.created_at
                FROM conversations c
                JOIN conversation_sessions s ON s.id = c.session_id
                WHERE s.session_key = :key
                ORDER BY c.created_at ASC, c.id ASC
            """),
            {"key": session_key},
        ).all()

        return [
            {
                "message": message,
                "response": response,
                "created_at": _iso(created_at),
            }
            for message, response, created_at in rows
        ]


def end_session(session_key: str) -> dict | None:
    """Termine une session : calcule et enregistre le résumé de fin.

    Retourne None si la session est inconnue. Rappeler la fonction sur une
    session déjà terminée renvoie la session existante sans la modifier.
    """
    with engine.begin() as conn:
        current = conn.execute(
            text("""
                SELECT id, ended_at
                FROM conversation_sessions
                WHERE session_key = :key
            """),
            {"key": session_key},
        ).mappings().first()

        if current is None:
            return None

        if current["ended_at"] is not None:
            row = conn.execute(
                text(f"""
                    SELECT {_SESSION_COLUMNS}
                    FROM conversation_sessions
                    WHERE id = :id
                """),
                {"id": current["id"]},
            ).mappings().one()

            return _row_to_session(row)

        exchanges = conn.execute(
            text("""
                SELECT message, response
                FROM conversations
                WHERE session_id = :id
                ORDER BY created_at ASC, id ASC
            """),
            {"id": current["id"]},
        ).all()

        summary = (
            build_session_summary(
                [(message, response) for message, response in exchanges]
            )
            or EMPTY_SESSION_SUMMARY
        )

        row = conn.execute(
            text(f"""
                UPDATE conversation_sessions
                SET
                    summary = :summary,
                    ended_at = NOW(),
                    updated_at = NOW()
                WHERE id = :id
                RETURNING {_SESSION_COLUMNS}
            """),
            {"summary": summary, "id": current["id"]},
        ).mappings().one()

        return _row_to_session(row)
