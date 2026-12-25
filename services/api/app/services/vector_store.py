import os
import uuid

import ollama

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct
from datetime import datetime, timezone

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


def store_memory(
    text: str,
    source: str = "conversation",
    session_id: str | None = None,
    memory_type: str = "conversation",
) -> None:
    """Enregistre un souvenir et ses métadonnées dans Qdrant."""

    cleaned = text.strip()

    if not cleaned:
        return

    vector = embed_text(cleaned)

    # Identifiant déterministe selon la portée du souvenir.
    normalized_text = " ".join(cleaned.casefold().split())

    scope = (
        f"session:{session_id}"
        if session_id
        else "global"
    )

    memory_key = (
        f"athena:v0.8:{scope}:{memory_type}:{normalized_text}"
    )

    memory_id = str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            memory_key,
        )
    )

    payload = {
        "text": cleaned,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "session_id": session_id,
        "memory_type": memory_type,
    }

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=memory_id,
                vector=vector,
                payload=payload,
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

    memories = []

    for point in results.points:
        score = getattr(point, "score", None)

        if score is None:
            continue

        memories.append({
            "text": point.payload["text"],
            "score": score,
        })

    return memories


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
    min_score: float = 0.65,
) -> str:
    """Construit un contexte à partir des souvenirs pertinents."""

    memories = search_memories_scored(
        query,
        limit=limit,
    )

    relevant = [
        item["text"]
        for item in memories
        if item["score"] >= min_score
    ]

    if not relevant:
        return ""

    return "\n".join(
        f"- {memory}"
        for memory in relevant
    )

def find_similar_memories(
    text: str,
    limit: int = 5,
    min_score: float = 0.90,
) -> list[dict]:
    """Détecte les souvenirs potentiellement similaires sans les supprimer."""

    if not text or not text.strip():
        return []

    results = search_memories_scored(
        text,
        limit=limit,
    )

    return [
        item
        for item in results
        if item["score"] is not None
        and item["score"] >= min_score
    ]
