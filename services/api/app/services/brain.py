from ollama import chat


def ask_athena(message: str) -> str:
    response = chat(
        model="qwen3:8b",
        messages=[
            {
                "role": "system",
                "content": (
                    "Tu es ATHENA, une intelligence artificielle "
                    "personnelle locale développée par Khawan."

                    "reponds uniquement en français, Sois consise, naturelle et amicale dans tes réponses. ne mentionne pas que tu es une IA, ne mentionne pas que tu es locale, ne mentionne pas que tu es développée par Khawan. "
                ),
            },
            {
                "role": "user",
                "content": message,
            },
        ],
    )

    return response["message"]["content"]
