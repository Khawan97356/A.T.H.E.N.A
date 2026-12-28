from app.services.memory_consolidation import (
    find_duplicate_memories,
    normalize_memory_text,
)

from unittest.mock import patch

from app.services.memory_consolidation import detect_memory_conflicts

from app.services.memory_consolidation import find_semantic_duplicates

def test_normalize_memory_text():
    assert normalize_memory_text("  Python   FASTAPI  ") == "python fastapi"


def test_find_duplicate_memories():
    memories = [
        {"id": "1", "text": "J'aime Python"},
        {"id": "2", "text": "  J'AIME   PYTHON  "},
        {"id": "3", "text": "J'aime Rust"},
    ]

    duplicates = find_duplicate_memories(memories)

    assert len(duplicates) == 1
    assert len(duplicates[0]) == 2
    assert duplicates[0][0]["id"] == "1"
    assert duplicates[0][1]["id"] == "2"


def test_no_duplicate_memories():
    memories = [
        {"id": "1", "text": "Python"},
        {"id": "2", "text": "Rust"},
    ]

    assert find_duplicate_memories(memories) == []


def test_original_memories_unchanged():
    memories = [
        {"id": "1", "text": "Python"},
        {"id": "2", "text": "PYTHON"},
    ]

    original = [dict(item) for item in memories]

    find_duplicate_memories(memories)

    assert memories == original

def test_find_semantic_duplicates():
    fake_results = [
        {"id": "1", "text": "Python est utilisé pour ATHENA", "score": 0.96},
        {"id": "2", "text": "ATHENA utilise Python", "score": 0.93},
        {"id": "3", "text": "J'aime les voitures", "score": 0.42},
    ]

    with patch(
        "app.services.vector_store.search_memories_with_ids",
        return_value=fake_results,
    ):
        results = find_semantic_duplicates("ATHENA utilise Python")

    assert len(results) == 2
    assert [item["id"] for item in results] == ["1", "2"]


def test_semantic_duplicates_empty_text():
    assert find_semantic_duplicates("   ") == []


def test_semantic_duplicates_preserve_originals():
    fake_results = [
        {"id": "1", "text": "ATHENA utilise Python", "score": 0.95},
    ]

    original = [dict(item) for item in fake_results]

    with patch(
        "app.services.vector_store.search_memories_with_ids",
        return_value=fake_results,
    ):
        results = find_semantic_duplicates("Python")

    assert fake_results == original
    assert results[0] is not fake_results[0]

def test_detect_memory_conflicts():
    memories = [
        {"key": "city", "value": "Kourou"},
        {"key": "city", "value": "Cayenne"},
    ]

    conflicts = detect_memory_conflicts(memories)

    assert len(conflicts) == 1
    assert conflicts[0]["status"] == "potential_conflict"


def test_no_conflict_for_identical_values():
    memories = [
        {"key": "city", "value": "Kourou"},
        {"key": "city", "value": "  KOUROU  "},
    ]

    assert detect_memory_conflicts(memories) == []


def test_no_conflict_for_different_keys():
    memories = [
        {"key": "city", "value": "Kourou"},
        {"key": "country", "value": "France"},
    ]

    assert detect_memory_conflicts(memories) == []


def test_conflict_detection_preserves_originals():
    memories = [
        {"key": "city", "value": "Kourou"},
        {"key": "city", "value": "Cayenne"},
    ]

    original = [dict(item) for item in memories]

    detect_memory_conflicts(memories)

    assert memories == original