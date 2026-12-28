"""Gestion non destructive de l'historique temporel des souvenirs."""

from datetime import datetime, timezone


def build_memory_timeline(memories: list[dict]) -> list[dict]:
    """Construit une chronologie sans modifier les souvenirs originaux."""

    timeline = []

    for memory in memories:
        item = dict(memory)

        timestamp = item.get("created_at")

        if not timestamp:
            continue

        try:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except (ValueError, TypeError, AttributeError):
            continue

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        item["_timestamp"] = parsed.astimezone(timezone.utc)
        timeline.append(item)

    timeline.sort(key=lambda item: item["_timestamp"])

    for item in timeline:
        del item["_timestamp"]

    return timeline


def get_current_memory(
    memories: list[dict],
    key: str,
) -> dict | None:
    """Retourne la dernière valeur connue pour une clé."""

    matching = [
        memory
        for memory in build_memory_timeline(memories)
        if memory.get("key") == key
    ]

    return matching[-1] if matching else None


def get_memory_history(
    memories: list[dict],
    key: str,
) -> list[dict]:
    """Retourne l'historique chronologique d'une information."""

    return [
        memory
        for memory in build_memory_timeline(memories)
        if memory.get("key") == key
    ]