from app.services.vector_store import (
    store_memory,
    search_memories,
)


def test_qdrant_store_and_search():

    store_memory(
        "Khawan souhaite devenir développeur au Canada."
    )

    results = search_memories(
        "Quels sont ses projets professionnels ?"
    )

    assert len(results) > 0

    assert any(
        "Canada" in result
        for result in results
    )