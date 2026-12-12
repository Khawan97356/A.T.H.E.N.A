from ollama import chat

from app.services.memory import (
    save_conversation,
    get_recent_conversations,
    get_memories,
    save_memory,
)


def extract_memories(message: str):
    message_lower = message.lower()

    # Nom
    if "je m'appelle " in message_lower:
        try:
            name = message.split("Je m'appelle ", 1)[1].strip()
            if name:
                save_memory("user_name", name)
        except Exception:
            pass

    # Projet
    if "mon projet s'appelle " in message_lower:
        try:
            project = message.split("s'appelle ", 1)[1].strip()
            if project:
                save_memory("project_name", project)
        except Exception:
            pass

    # Langue préférée
    if "ma langue préférée est " in message_lower:
        try:
            language = message.split("est ", 1)[1].strip()
            if language:
                save_memory("preferred_language", language)
        except Exception:
            pass

    # Lieu de résidence
    if "j'habite à " in message_lower:
        try:
            location = message.split("j'habite à ", 1)[1].strip()
            if location:
                save_memory("location", location)
        except Exception:
            pass


def ask_athena(message: str) -> str:

    extract_memories(message)

    conversations = get_recent_conversations()

    history = []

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

    memories = get_memories()

    memory_content = ""

    for key, value in memories:
        memory_content += f"- {key}: {value}\n"

    messages = [
        {
            "role": "system",
            "content": (
                "Tu es ATHENA, l'assistante personnelle de Khawan.\n"
                "Tu réponds uniquement en français.\n"
                "Tu es utile, concise, naturelle et amicale.\n"
                "Tu peux utiliser les mémoires enregistrées pour répondre.\n\n"
                "MÉMOIRES UTILISATEUR :\n"
                f"{memory_content}\n"
            ),
        }
    ]

    messages.extend(history)

    messages.append(
        {
            "role": "user",
            "content": message,
        }
    )

    response = chat(
        model="qwen3:8b",
        messages=messages,
    )

    answer = response["message"]["content"]

    save_conversation(
        message=message,
        response=answer,
    )

    return answer