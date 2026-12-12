from sqlalchemy import text
from app.database.connection import engine


def save_conversation(message: str, response: str):
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO conversations (message, response)
                VALUES (:message, :response)
            """),
            {
                "message": message,
                "response": response
            }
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
            {"limit": limit}
        )

        return result.fetchall()


def get_memories():
    with engine.begin() as conn:
        result = conn.execute(
            text("""
                SELECT memory_key, memory_value
                FROM memories
            """)
        )

        return result.fetchall()


def save_memory(key: str, value: str):
    with engine.begin() as conn:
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
                    memory_value = EXCLUDED.memory_value
            """),
            {
                "key": key,
                "value": value
            }
        )