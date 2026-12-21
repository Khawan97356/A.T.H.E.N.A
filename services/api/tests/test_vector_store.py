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
                    }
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
        "search_memories",
        lambda query, limit: [
            "Khawan développe ATHENA.",
            "Khawan utilise React et FastAPI.",
        ],
    )

    context = vector_store.get_semantic_context(
        "Quels projets développe Khawan ?"
    )

    assert "ATHENA" in context
    assert "React" in context
    assert "FastAPI" in context


def test_empty_semantic_context(monkeypatch):

    monkeypatch.setattr(
        vector_store,
        "search_memories",
        lambda query, limit: [],
    )

    context = vector_store.get_semantic_context(
        "Une question sans souvenir"
    )

    assert context == ""