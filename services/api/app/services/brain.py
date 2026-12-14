"""Dialogue avec ATHENA : historique, mémoire, appel du modèle."""

import logging
import os

from ollama import chat

from app.services.context import build_user_context
from app.services.extraction.memory_extractor import extract_memories_with_llm
from app.services.memory import (
    get_recent_conversations,
    save_conversation,
    save_memories,
)

logger = logging.getLogger(__name__)

CHAT_MODEL = os.getenv("ATHENA_CHAT_MODEL", "qwen3:8b")
HISTORY_LIMIT = int(os.getenv("ATHENA_HISTORY_LIMIT", "10"))

SYSTEM_PROMPT = (
    "Tu es ATHENA, l'assistante personnelle de Khawan.\n"
    "Tu réponds uniquement en français.\n"
    "Tu es utile, concise, naturelle et amicale.\n"
    "Tu peux utiliser les mémoires enregistrées pour répondre.\n"
)


def remember(message: str) -> dict[str, str]:
    """
    Extrait les souvenirs du message et les enregistre.

    Appelée en arrière-plan : une erreur ici ne casse pas la réponse.
    """
    memories = extract_memories_with_llm(message)

    if not memories:
        return {}

    try:
        save_memories(memories)
    except Exception:
        logger.warning(
            "Souvenirs non enregistrés",
            exc_info=True,
        )
        return {}

    return memories


def _history() -> list[dict[str, str]]:
    conversations = get_recent_conversations(
        limit=HISTORY_LIMIT
    )

    history: list[dict[str, str]] = []

    for user_msg, assistant_msg in reversed(conversations):
        history.append(
            {
                "role": "user",
                "content": user_msg,
            }
        )

        history.append(
            {
                "role": "assistant",
                "content": assistant_msg,
            }
        )

    return history


def ask_athena(message: str) -> str:
    system = (
        f"{SYSTEM_PROMPT}\n"
        "MÉMOIRES UTILISATEUR :\n"
        f"{build_user_context()}\n"
    )

    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": system,
        }
    ]

    messages.extend(_history())

    messages.append(
        {
            "role": "user",
            "content": message,
        }
    )

    response = chat(
        model=CHAT_MODEL,
        messages=messages,
        options={
            "temperature": 0.7,
        },
    )

    answer = response["message"]["content"]

    save_conversation(
        message=message,
        response=answer,
    )

    return answer