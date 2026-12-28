import os
import uuid

import ollama

import logging

from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct
from datetime import datetime, timezone

from app.services.memory_filter import filter_trusted_memories

from app.services.memory_ranking import rank_memories

from qdrant_client.models import SetPayloadOperation

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))

EMBED_MODEL = os.getenv("ATHENA_EMBED_MODEL", "nomic-embed-text")

logger = logging.getLogger(__name__)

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

    # Vérifier si le souvenir existe déjà.
    existing_points = client.retrieve(
        collection_name=COLLECTION_NAME,
        ids=[memory_id],
        with_payload=True,
        with_vectors=False,
    )

    now =datetime.now(timezone.utc).isoformat()

    created_at = now 

    
    if existing_points:
        existing_payload = existing_points[0].payload or {}
        created_at = existing_payload.get("created_at") or now
 
    payload = {
        "text": cleaned,
        "created_at": created_at,
        "updated_at": now,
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

def search_memories_with_ids(
    query: str,
    limit: int = 5,
) -> list[dict]:
    """Recherche les souvenirs avec leurs identifiants Qdrant."""

    if not query or not query.strip():
        return []

    vector = embed_text(query)

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=limit,
        with_payload=True,
    )

    memories = []

    for point in results.points:
        payload = point.payload or {}

        text = payload.get("text")
        score = getattr(point, "score", None)

        if not isinstance(text, str) or not text.strip():
            continue

        if score is None:
            continue

        memories.append({
            "id": str(point.id),
            "text": text,
            "score": score,
            "source": payload.get("source"),
            "memory_type": payload.get("memory_type"),
            "session_id": payload.get("session_id"),
            "created_at": payload.get("created_at"),
            "updated_at": payload.get("updated_at"),
            "last_accessed_at": payload.get("last_accessed_at"),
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
    """Construit un contexte à partir des souvenirs pertinents et classés."""

    if not query or not query.strip():
        return ""

    memories = search_memories_with_ids(
        query,
        limit=limit,    
    )

    memories = filter_trusted_memories(memories)

    relevant = [
        item
        for item in memories
        if item["score"] >= min_score
    ]

    if not relevant:
        return ""

    ranked = rank_memories(relevant)

    for memory in ranked:
        try:
            touch_memory_access(memory["id"])
        except Exception:
            logger.warning(
                "Impossible de mettre à jour last_accessed_at pour %s",
                memory["id"],
                exc_info=True,
            )

    return "\n".join(
        f"- {memory['text']}"
        for memory in ranked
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

def touch_memory_access(memory_id: str | int) -> None:
    """Actualise la dernière consultation d'un souvenir Qdrant."""

    if memory_id is None:
        return

    raw_id = str(memory_id).strip()

    if not raw_id:
        return

    # Qdrant accepte les entiers non signés et les UUID.
    if raw_id.isascii() and raw_id.isdecimal():
        point_id = int(raw_id)

        if point_id >= 2**64:
            raise ValueError("Identifiant Qdrant hors limites")
    else:
        try:
            point_id = str(UUID(raw_id))
        except ValueError as exc:
            raise ValueError(
                f"Identifiant Qdrant invalide : {raw_id}"
            ) from exc

    now = datetime.now(timezone.utc).isoformat()

    client.set_payload(
        collection_name=COLLECTION_NAME,
        payload={
            "last_accessed_at": now,
        },
        points=[point_id],
        wait=True,
    )
