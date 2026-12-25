from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services import vector_store
from qdrant_client.models import Filter, FieldCondition, MatchValue

def test_embed_text(monkeypatch, sample_vector):

    def fake_embed(model, input):
        assert model == "nomic-embed-text"
        assert input == "Bonjour ATHENA"

        return SimpleNamespace(
            embeddings=[sample_vector]
        )

    monkeypatch.setattr(
        vector_store.ollama,
        "embed",
        fake_embed,
    )

    vector = vector_store.embed_text(
        "Bonjour ATHENA"
    )

    assert isinstance(vector, list)
    assert len(vector) == 768
    assert vector == sample_vector


def test_store_memory(monkeypatch, sample_vector):

    fake_client = MagicMock()

    monkeypatch.setattr(
        vector_store,
        "client",
        fake_client,
    )

    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    text = (
        "Khawan souhaite devenir "
        "développeur au Canada."
    )

    vector_store.store_memory(text)

    fake_client.upsert.assert_called_once()

    kwargs = fake_client.upsert.call_args.kwargs

    assert (
        kwargs["collection_name"]
        == "athena_memories"
    )

    point = kwargs["points"][0]

    assert point.vector == sample_vector
    assert point.payload["text"] == text


def test_search_memories(monkeypatch, sample_vector):

    fake_client = MagicMock()

    fake_client.query_points.return_value = (
        SimpleNamespace(
            points=[
                SimpleNamespace(
                    payload={
                        "text": (
                            "Khawan souhaite devenir "
                            "développeur au Canada."
                        )
                    },
                    score=0.90,
                )
            ]
        )
    )

    monkeypatch.setattr(
        vector_store,
        "client",
        fake_client,
    )

    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    results = vector_store.search_memories(
        "Quels sont mes projets professionnels ?"
    )

    assert len(results) == 1

    assert "Canada" in results[0]

    fake_client.query_points.assert_called_once_with(
        collection_name="athena_memories",
        query=sample_vector,
        limit=5,
    )


def test_search_memories_scored(monkeypatch, sample_vector):

    fake_client = MagicMock()

    fake_client.query_points.return_value = SimpleNamespace(
        points=[
            SimpleNamespace(
                payload={"text": "Khawan developpe ATHENA."},
                score=0.82,
            ),
            SimpleNamespace(
                payload={"text": "Khawan utilise React."},
                score=0.41,
            ),
        ]
    )

    monkeypatch.setattr(vector_store, "client", fake_client)
    monkeypatch.setattr(vector_store, "embed_text", lambda text: sample_vector)

    results = vector_store.search_memories_scored("mes projets", limit=2)

    assert results == [
        {"text": "Khawan developpe ATHENA.", "score": 0.82},
        {"text": "Khawan utilise React.", "score": 0.41},
    ]
    fake_client.query_points.assert_called_once_with(
        collection_name="athena_memories",
        query=sample_vector,
        limit=2,
    )


def test_get_semantic_context(monkeypatch):
    monkeypatch.setattr(
        vector_store,
        "search_memories_scored",
        lambda query, limit: [
            {
                "text": "Khawan développe ATHENA.",
                "score": 0.90,
            },
            {
                "text": "Khawan utilise React et FastAPI.",
                "score": 0.85,
            },
            {
                "text": "Souvenir peu pertinent.",
                "score": 0.30,
            },
        ],
    )

    context = vector_store.get_semantic_context(
        "Quels projets développe Khawan ?"
    )

    assert "ATHENA" in context
    assert "React" in context
    assert "FastAPI" in context
    assert "Souvenir peu pertinent" not in context


def test_empty_semantic_context(monkeypatch):

    monkeypatch.setattr(
        vector_store,
        "search_memories_scored",
        lambda query, limit: [],
    )

    context = vector_store.get_semantic_context(
        "Une question sans souvenir"
    )

    assert context == ""

def test_store_memory_uses_same_id_for_same_text(monkeypatch, sample_vector):
    fake_client = MagicMock()

    monkeypatch.setattr(vector_store, "client", fake_client)
    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    text = "Khawan développe ATHENA."

    vector_store.store_memory(text)
    vector_store.store_memory(text)

    assert fake_client.upsert.call_count == 2

    first_id = fake_client.upsert.call_args_list[0].kwargs["points"][0].id
    second_id = fake_client.upsert.call_args_list[1].kwargs["points"][0].id

    assert first_id == second_id

def test_find_similar_memories(monkeypatch):
    memories = [
        {
            "text": "Khawan développe ATHENA avec Python.",
            "score": 0.96,
        },
        {
            "text": "Khawan utilise React.",
            "score": 0.72,
        },
        {
            "text": "Khawan habite à Kourou.",
            "score": 0.35,
        },
    ]

    monkeypatch.setattr(
        vector_store,
        "search_memories_scored",
        lambda text, limit: memories,
    )

    results = vector_store.find_similar_memories(
        "Mon assistant ATHENA utilise Python.",
        min_score=0.90,
    )

    assert len(results) == 1
    assert results[0]["score"] == 0.96
    assert "ATHENA" in results[0]["text"]

def test_store_memory_with_metadata(monkeypatch, sample_vector):
    fake_client = MagicMock()

    monkeypatch.setattr(vector_store, "client", fake_client)
    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    vector_store.store_memory(
        "Khawan développe ATHENA.",
        source="chat",
        session_id="session-123",
        memory_type="conversation",
    )

    point = fake_client.upsert.call_args.kwargs["points"][0]
    payload = point.payload

    assert payload["text"] == "Khawan développe ATHENA."
    assert payload["source"] == "chat"
    assert payload["session_id"] == "session-123"
    assert payload["memory_type"] == "conversation"
    assert "created_at" in payload

def search_session_memories(
    query: str,
    session_id: str,
    limit: int = 5,
    min_score: float = 0.65,
) -> list[dict]:
    """Recherche les souvenirs appartenant à une session précise."""

    if not query.strip() or not session_id.strip():
        return []

    vector = embed_text(query)

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="session_id",
                    match=MatchValue(value=session_id),
                )
            ]
        ),
        limit=limit,
        with_payload=True,
    )

    memories = []

    for point in results.points:
        score = getattr(point, "score", None)
        payload = point.payload or {}

        if score is None or score < min_score:
            continue

        text = payload.get("text")

        if not isinstance(text, str) or not text.strip():
            continue

        memories.append({
            "text": text,
            "score": score,
            "session_id": session_id,
        })

    return memories

def test_same_text_different_sessions_have_different_ids(
    monkeypatch,
    sample_vector,
):
    fake_client = MagicMock()

    monkeypatch.setattr(vector_store, "client", fake_client)
    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    text = "Khawan développe ATHENA."

    vector_store.store_memory(
        text,
        session_id="session-1",
    )

    vector_store.store_memory(
        text,
        session_id="session-2",
    )

    calls = fake_client.upsert.call_args_list

    first_id = calls[0].kwargs["points"][0].id
    second_id = calls[1].kwargs["points"][0].id

    assert first_id != second_id


def test_same_text_same_session_keeps_same_id(
    monkeypatch,
    sample_vector,
):
    fake_client = MagicMock()

    monkeypatch.setattr(vector_store, "client", fake_client)
    monkeypatch.setattr(
        vector_store,
        "embed_text",
        lambda text: sample_vector,
    )

    text = "Khawan développe ATHENA."

    vector_store.store_memory(
        text,
        session_id="session-1",
    )

    vector_store.store_memory(
        text,
        session_id="session-1",
    )

    calls = fake_client.upsert.call_args_list

    first_id = calls[0].kwargs["points"][0].id
    second_id = calls[1].kwargs["points"][0].id

    assert first_id == second_id