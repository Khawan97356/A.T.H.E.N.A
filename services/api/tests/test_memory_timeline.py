from app.services.memory_timeline import (
    build_memory_timeline,
    get_current_memory,
    get_memory_history,
)


def test_memory_timeline_order():
    memories = [
        {
            "key": "city",
            "value": "Cayenne",
            "created_at": "2026-06-01T10:00:00",
        },
        {
            "key": "city",
            "value": "Kourou",
            "created_at": "2026-01-01T10:00:00",
        },
    ]

    timeline = build_memory_timeline(memories)

    assert timeline[0]["value"] == "Kourou"
    assert timeline[1]["value"] == "Cayenne"


def test_current_memory():
    memories = [
        {
            "key": "city",
            "value": "Kourou",
            "created_at": "2026-01-01T10:00:00",
        },
        {
            "key": "city",
            "value": "Cayenne",
            "created_at": "2026-06-01T10:00:00",
        },
    ]

    current = get_current_memory(memories, "city")

    assert current["value"] == "Cayenne"


def test_memory_history():
    memories = [
        {
            "key": "city",
            "value": "Kourou",
            "created_at": "2026-01-01T10:00:00",
        },
        {
            "key": "city",
            "value": "Cayenne",
            "created_at": "2026-06-01T10:00:00",
        },
    ]

    history = get_memory_history(memories, "city")

    assert len(history) == 2


def test_timeline_preserves_originals():
    memories = [
        {
            "key": "city",
            "value": "Kourou",
            "created_at": "2026-01-01T10:00:00",
        }
    ]

    original = [dict(item) for item in memories]

    build_memory_timeline(memories)

    assert memories == original