from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services import vector_store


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