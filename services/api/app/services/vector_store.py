import uuid

import ollama

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

client = QdrantClient(
    host="localhost",
    port=6333,
)

COLLECTION_NAME = "athena_memories"


def embed_text(text: str):
    response = ollama.embed(
        model="nomic-embed-text",
        input=text,
    )

    return response.embeddings[0]


def store_memory(text: str):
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


def search_memories(query: str, limit: int = 5):
    vector = embed_text(query)

    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=limit,
    )

    return [
        point.payload["text"]
        for point in result.points
    ]