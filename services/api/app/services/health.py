"""Contrôles d'état des dépendances d'ATHENA."""

import logging
import os

from sqlalchemy import text

from app.database.connection import engine

logger = logging.getLogger(__name__)

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
HEALTH_TIMEOUT = 2.0


def check_database() -> bool:
    try:
        with engine.begin() as conn:
            conn.execute(
                text("SELECT 1")
            )

        return True

    except Exception:
        logger.warning("Base de données indisponible", exc_info=True)
        return False


def check_ollama() -> bool:
    """Vrai si le serveur Ollama répond en moins de HEALTH_TIMEOUT secondes."""
    try:
        from ollama import Client

        Client(
            host=OLLAMA_HOST,
            timeout=HEALTH_TIMEOUT,
        ).list()

        return True

    except Exception:
        logger.warning("Ollama indisponible", exc_info=True)
        return False


def check_qdrant() -> bool:
    try:
        from app.services.vector_store import client

        client.get_collections()

        return True

    except Exception:
        logger.warning("Qdrant indisponible", exc_info=True)
        return False
