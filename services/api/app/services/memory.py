"""Accès à la mémoire persistante (PostgreSQL)."""

from sqlalchemy import text

from app.database.connection import engine

DEFAULT_MEMORY_LIMIT = 30


def save_conversation(message: str, response: str):
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO conversations (message, response)
                VALUES (:message, :response)
            """),
            {
                "message": message,
                "response": response,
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


def save_memories(memories: dict[str, str]) -> int:
    """Enregistre plusieurs souvenirs dans une seule transaction."""
    if not memories:
        return 0

    with engine.begin() as conn:
        for key, value in memories.items():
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
                    "value": value,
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
