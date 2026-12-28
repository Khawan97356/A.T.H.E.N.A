"""Accès à la mémoire persistante (PostgreSQL)."""

from sqlalchemy import text

from app.database.connection import engine
from app.services.sessions import touch_session

DEFAULT_MEMORY_LIMIT = 30
LIST_MEMORY_KEYS = frozenset({"technologies", "interests"})
MAX_MEMORY_VALUE_LENGTH = 200


def merge_list_memory_values(
    existing: str | None,
    incoming: str,
    max_length: int = MAX_MEMORY_VALUE_LENGTH,
) -> str:
    """Fusionne deux listes séparées par des virgules sans doublons (insensible à la casse).

    En cas de dépassement de max_length, conserve prioritairement les éléments
    les plus récents (issus de incoming).
    """
    existing_items = [
        item.strip()
        for item in (existing or "").split(",")
        if item.strip()
    ]
    incoming_items = [
        item.strip()
        for item in incoming.split(",")
        if item.strip()
    ]

    merged: list[str] = []
    seen: set[str] = set()

    for item in (*existing_items, *incoming_items):
        normalized = item.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        merged.append(item)

    joined = ", ".join(merged)
    if len(joined) <= max_length:
        return joined

    # Conserve d'abord les valeurs les plus récentes (fin de liste) jusqu'à max_length.
    kept: list[str] = []
    for item in reversed(merged):
        candidate = ", ".join([item, *kept])
        if len(candidate) <= max_length:
            kept.insert(0, item)

    return ", ".join(kept) if kept else incoming[:max_length]


def save_conversation(
    message: str,
    response: str,
    session_id: str | None = None,
):
    """Enregistre un échange.

    Si session_id est fourni, l'échange est rattaché à sa session
    (créée ou mise à jour dans la même transaction).
    """
    with engine.begin() as conn:
        db_session_id = None

        if session_id:
            db_session_id = touch_session(conn, session_id, message)

        conn.execute(
            text("""
                INSERT INTO conversations (message, response, session_id)
                VALUES (:message, :response, :session_id)
            """),
            {
                "message": message,
                "response": response,
                "session_id": db_session_id,
            },
        )


def get_recent_conversations(limit: int = 10):
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT message, response
                FROM conversations
                ORDER BY created_at DESC
                LIMIT :limit
            """),
            {"limit": limit},
        )

        return result.fetchall()


def get_conversations(limit: int = 20):
    """Historique complet (question, réponse, date), du plus récent au plus ancien."""
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT message, response, created_at
                FROM conversations
                ORDER BY created_at DESC
                LIMIT :limit
            """),
            {"limit": limit},
        )

        return result.fetchall()


def get_memories(limit: int = DEFAULT_MEMORY_LIMIT):
    """Retourne les souvenirs les plus récents.

    On plafonne : tous les souvenirs ne peuvent pas tenir dans le prompt.
    """
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT memory_key, memory_value
                FROM memories
                ORDER BY updated_at DESC, memory_key ASC
                LIMIT :limit
            """),
            {"limit": limit},
        )

        return result.fetchall()


def search_memories(query: str, limit: int = DEFAULT_MEMORY_LIMIT):
    """Recherche simple (sans accents ni majuscules) sur la clé ou la valeur."""
    cleaned = query.strip()

    if not cleaned:
        return []

    escaped = (
        cleaned
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT memory_key, memory_value
                FROM memories
                WHERE memory_key ILIKE :pattern ESCAPE '\\'
                   OR memory_value ILIKE :pattern ESCAPE '\\'
                ORDER BY updated_at DESC, memory_key ASC
                LIMIT :limit
            """),
            {
                "pattern": f"%{escaped}%",
                "limit": limit,
            },
        )

        return result.fetchall()


def save_memory(key: str, value: str) -> None:
    save_memories({key: value})


def save_memories(memories: dict[str, str], *, consolidate: bool = True) -> int:
    """Enregistre plusieurs souvenirs dans une seule transaction.

    Lorsque consolidate=True, les clés de type liste (technologies, interests)
    sont fusionnées avec les valeurs existantes au lieu d'être écrasées.
    Les clés scalaires gardent la valeur la plus récente.
    """
    if not memories:
        return 0

    list_keys_present = (
        [key for key in memories if key in LIST_MEMORY_KEYS]
        if consolidate
        else []
    )

    with engine.begin() as conn:
        existing_lists: dict[str, str] = {}
        if list_keys_present:
            rows = conn.execute(
                text("""
                    SELECT memory_key, memory_value
                    FROM memories
                    WHERE memory_key = ANY(:keys)
                """),
                {"keys": list_keys_present},
            ).fetchall()
            existing_lists = {key: value for key, value in rows}

        for key, value in memories.items():
            final_value = (
                merge_list_memory_values(existing_lists.get(key), value)
                if key in existing_lists
                else value
            )

            # Lire et verrouiller la valeur actuelle.
            previous = conn.execute(
                text("""
                    SELECT memory_value
                    FROM memories
                    WHERE memory_key = :key
                    FOR UPDATE
                """),
                {"key": key},
            ).scalar_one_or_none()

            # Historiser uniquement les changements.
            if previous is not None and previous != final_value:
                conn.execute(
                    text("""
                        INSERT INTO memory_history (
                            memory_key,
                            old_value,
                            new_value
                        )
                        VALUES (
                            :key,
                            :old_value,
                            :new_value
                        )
                    """),
                    {
                        "key": key,
                        "old_value": previous,
                        "new_value": final_value,
                    },
                )
                
            conn.execute(
                text("""
                    INSERT INTO memories (
                        memory_key,
                        memory_value
                    )
                    VALUES (
                        :key,
                        :value
                    )
                    ON CONFLICT (memory_key)
                    DO UPDATE SET
                        memory_value = EXCLUDED.memory_value,
                        updated_at = NOW()
                """),
                {
                    "key": key,
                    "value": final_value,
                },
            )

    return len(memories)


def update_memory(key: str, value: str) -> bool:
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE memories
                SET
                    memory_value = :value,
                    updated_at = NOW()
                WHERE memory_key = :key
            """),
            {
                "key": key,
                "value": value,
            },
        )

        return result.rowcount > 0


def delete_memory(key: str) -> bool:
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                DELETE FROM memories
                WHERE memory_key = :key
            """),
            {"key": key},
        )

        return result.rowcount > 0


def get_memory(key: str):
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT memory_value
                FROM memories
                WHERE memory_key = :key
            """),
            {
                "key": key,
            },
        )

        return result.scalar()
