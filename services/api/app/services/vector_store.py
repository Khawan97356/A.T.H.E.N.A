import os
import uuid

import ollama

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))

EMBED_MODEL = os.getenv("ATHENA_EMBED_MODEL", "nomic-embed-text")

client = QdrantClient(
    host=QDRANT_HOST,
    port=QDRANT_PORT,
)

COLLECTION_NAME = "athena_memories"


def embed_text(text: str) -> list[float]:
    """
    Génère un embedding avec nomic-embed-text.
    """

    response = ollama.embed(
        model=EMBED_MODEL,
        input=text,
    )

    return response.embeddings[0]


def store_memory(text: str) -> None:
    """
    Stocke un souvenir dans Qdrant.
    """

    vector = embed_text(text)

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=uuid.uuid4().int % (2**63 - 1),
                vector=vector,
                payload={
                    "text": text,
                },
            )
        ],
    )


def search_memories_scored(
    query: str,
    limit: int = 5,
) -> list[dict]:
    """
    Recherche des souvenirs similaires avec leur score de proximité.
    """

    vector = embed_text(query)

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=limit,
    )

    return [
        {
            "text": point.payload["text"],
            "score": getattr(point, "score", None),
        }
        for point in results.points
    ]


def search_memories(
    query: str,
    limit: int = 5,
) -> list[str]:
    """
    Recherche des souvenirs similaires.
    """

    return [
        item["text"]
        for item in search_memories_scored(query, limit=limit)
    ]


def get_semantic_context(
    query: str,
    limit: int = 5,
) -> str:
    """
    Retourne les souvenirs sous forme de texte
    prêt à être injecté dans le prompt.
    """

    memories = search_memories(
        query,
        limit=limit,
    )

    if not memories:
        return ""

    return "\n".join(
        f"- {memory}"
        for memory in memories
    )
