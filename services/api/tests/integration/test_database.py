from sqlalchemy import text

from app.database.connection import engine

from app.services.memory import (
    save_conversation,
    get_recent_conversations,
)


def test_database_connection():

    with engine.begin() as conn:

        result = conn.execute(
            text("SELECT 1")
        )

        value = result.scalar()

    assert value == 1