"""Applique les migrations .sql du dossier, dans l'ordre alphabétique.

Usage, depuis services/api (avec le venv actif) :
    python -m migrations.run
"""

import sys
from pathlib import Path

from sqlalchemy import text

from app.database.connection import engine

MIGRATIONS_DIR = Path(__file__).parent


def _statements(sql: str) -> list[str]:
    """Découpe le fichier en instructions, en ignorant les commentaires."""
    lines = [
        line
        for line in sql.splitlines()
        if not line.strip().startswith("--")
    ]

    body = "\n".join(lines)

    return [statement.strip() for statement in body.split(";") if statement.strip()]


def main() -> int:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))

    if not files:
        print("Aucune migration trouvée.")
        return 1

    for path in files:
        statements = _statements(path.read_text(encoding="utf-8"))

        with engine.begin() as conn:
            for statement in statements:
                conn.execute(text(statement))

        print(f"OK  {path.name}  ({len(statements)} instructions)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
