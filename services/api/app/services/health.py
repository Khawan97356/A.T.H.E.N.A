from sqlalchemy import text

from app.database.connection import engine


def check_database() -> bool:
    try:
        with engine.begin() as conn:
            conn.execute(
                text("SELECT 1")
            )

        return True

    except Exception:
        return False