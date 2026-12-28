from copy import deepcopy
from datetime import datetime, timezone

from app.services.memory_ranking import rank_memories


NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)


def test_semantic_relevance_has_priority():
    memories = [
        {
            "text": "Souvenir très pertinent",
            "score": 0.95,
        },
        {
            "text": "Souvenir peu pertinent",
            "score": 0.30,
            "updated_at": "2026-12-25T00:00:00+00:00",
        },
    ]

    results = rank_memories(memories, now=NOW)

    assert results[0]["text"] == "Souvenir très pertinent"


def test_recent_memory_gets_bonus():
    memories = [
        {
            "text": "Ancien souvenir",
            "score": 0.80,
            "updated_at": "2026-01-01T00:00:00+00:00",
        },
        {
            "text": "Souvenir récent",
            "score": 0.80,
            "updated_at": "2026-12-24T00:00:00+00:00",
        },
    ]

    results = rank_memories(memories, now=NOW)

    assert results[0]["text"] == "Souvenir récent"


def test_missing_metadata_does_not_crash():
    memories = [
        {
            "text": "Ancien souvenir sans métadonnées",
            "score": 0.75,
        }
    ]

    results = rank_memories(memories, now=NOW)

    assert len(results) == 1
    assert "ranking_score" in results[0]


def test_ranking_does_not_modify_original_memories():
    memories = [
        {
            "text": "Khawan développe ATHENA",
            "score": 0.90,
        }
    ]

    original = deepcopy(memories)

    rank_memories(memories, now=NOW)

    assert memories == original

def test_recently_accessed_memory_gets_bonus():
    memories = [
        {
            "text": "Souvenir rarement consulté",
            "score": 0.85,
            "updated_at": "2026-12-01T00:00:00+00:00",
            "last_accessed_at": "2026-01-01T00:00:00+00:00",
        },
        {
            "text": "Souvenir récemment consulté",
            "score": 0.85,
            "updated_at": "2026-12-01T00:00:00+00:00",
            "last_accessed_at": "2026-12-24T00:00:00+00:00",
        },
    ]

    results = rank_memories(memories, now=NOW)

    assert results[0]["text"] == "Souvenir récemment consulté"

def test_relevance_outweighs_recency():
    memories = [
        {
            "text": "Souvenir très pertinent",
            "score": 0.95,
        },
        {
            "text": "Souvenir récent mais moins pertinent",
            "score": 0.65,
            "updated_at": "2026-12-25T00:00:00+00:00",
            "last_accessed_at": "2026-12-25T00:00:00+00:00",
        },
    ]

    results = rank_memories(memories, now=NOW)

    assert results[0]["text"] == "Souvenir très pertinent"

def test_user_statement_gets_source_bonus():
    memories = [
        {
            "id": "old",
            "score": 0.90,
            "source": "chat",
            "memory_type": "conversation",
        },
        {
            "id": "user",
            "score": 0.90,
            "source": "user",
            "memory_type": "user_statement",
        },
    ]

    ranked = rank_memories(memories)

    assert ranked[0]["id"] == "user"
    assert ranked[0]["ranking_score"] > ranked[1]["ranking_score"]