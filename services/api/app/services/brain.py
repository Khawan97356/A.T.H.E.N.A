from ollama import chat

from app.services.memory import (
    save_conversation,
    get_recent_conversations,
    get_memories,
    save_memory,
    extract_memories_with_llm,
)


def extract_memories(message: str):
    message_lower = message.lower()

    # Nom
    if "je m'appelle " in message_lower:
        try:
            value = message.split("Je m'appelle ", 1)[1].strip()
            if value:
                save_memory("user_name", value)
        except Exception:
            pass

    elif "je m appelle " in message_lower:
        try:
            value = message.split("Je m appelle ", 1)[1].strip()
            if value:
                save_memory("user_name", value)
        except Exception:
            pass

    # Projet
    if "mon projet s'appelle " in message_lower:
        try:
            value = message.split("s'appelle ", 1)[1].strip()
            if value:
                save_memory("project_name", value)
        except Exception:
            pass

    elif "mon projet s appelle " in message_lower:
        try:
            value = message.split("s appelle ", 1)[1].strip()
            if value:
                save_memory("project_name", value)
        except Exception:
            pass

    # Langue préférée
    if "ma langue préférée est " in message_lower:
        try:
            value = message.split("est ", 1)[1].strip()
            if value:
                save_memory("preferred_language", value)
        except Exception:
            pass

    # Lieu de résidence
    if "j'habite à " in message_lower:
        try:
            value = message.split("j'habite à ", 1)[1].strip()
            if value:
                save_memory("location", value)
        except Exception:
            pass

    elif "j habite à " in message_lower:
        try:
            location = message.split("à", 1)[1].strip()
            if location:
                save_memory("location", location)
        except Exception:
            pass

memories_found = extract_memories_with_llm(message)

for key, value in memories_found.items():
    save_memory(key, value)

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