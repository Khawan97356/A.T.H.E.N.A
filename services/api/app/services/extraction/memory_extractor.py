from ollama import chat
import json


def extract_memories_with_llm(message: str):

    prompt = f"""
Tu es un extracteur d'informations.

Analyse le message utilisateur.

Retourne uniquement un JSON valide.

Extrait toutes les informations permanentes ou utiles à retenir :

- nom de l'utilisateur
- projet
- ville
- langage préféré
- technologies
- travail
- centres d'intérêt

Exemple :

{{
    "user_name": "Khawan",
    "project_name": "ATHENA",
    "backend": "FastAPI",
    "location": "Kourou"
}}

Message :

{message}
"""

    response = chat(
        model="qwen3:8b",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    try:
        return json.loads(
            response["message"]["content"]
        )

    except Exception:
        return {}