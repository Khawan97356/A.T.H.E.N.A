from copy import deepcopy

from app.services.memory_filter import filter_trusted_memories


def test_filter_trusted_memories():
    memories = [
        {
            "id": "1",
            "source": "user",
            "memory_type": "user_statement",
            "text": "Je développe ATHENA.",
        },
        {
            "id": "2",
            "source": "chat",
            "memory_type": "conversation",
            "text": "ATHENA : Tu habites sur Mars.",
        },
    ]

    result = filter_trusted_memories(memories)

    assert len(result) == 1
    assert result[0]["id"] == "1"


def test_filter_unknown_source():
    memories = [
        {
            "id": "1",
            "text": "Souvenir sans provenance",
        },
    ]

    assert filter_trusted_memories(memories) == []


def test_filter_preserves_originals():
    memories = [
        {
            "id": "1",
            "source": "user",
            "memory_type": "user_statement",
            "text": "Je développe ATHENA.",
        },
    ]

    original = deepcopy(memories)

    filter_trusted_memories(memories)

    assert memories == original