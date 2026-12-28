"""Consolidation non destructive des souvenirs ATHENA."""

import re
import unicodedata


def normalize_memory_text(text: str) -> str:
    """Normalise un texte pour comparer les souvenirs."""

    normalized = unicodedata.normalize("NFKC", text)

    normalized = re.sub(r"\s+", " ", normalized)

    return normalized.strip().casefold()


def find_duplicate_memories(memories: list[dict]) -> list[list[dict]]:
    """Regroupe les souvenirs identiques sans modifier les originaux."""

    groups: dict[str, list[dict]] = {}

    for memory in memories:
        content = memory.get("text")

        if not isinstance(content, str) or not content.strip():
            continue

        normalized = normalize_memory_text(content)

        groups.setdefault(normalized, []).append(memory)

    return [
        group
        for group in groups.values()
        if len(group) > 1
    ]

def find_semantic_duplicates(
    text: str,
    *,
    min_score: float = 0.90,
    limit: int = 5,
) -> list[dict]:
    """Recherche les souvenirs sémantiquement proches sans les modifier."""

    if not text or not text.strip():
        return []

    from app.services.vector_store import search_memories_with_ids

    results = search_memories_with_ids(
        text,
        limit=limit,
    )

    return [
        dict(memory)
        for memory in results
        if memory.get("score") is not None
        and memory["score"] >= min_score
    ]

def detect_memory_conflicts(memories: list[dict]) -> list[dict]:
    """Détecte les valeurs différentes pour une même clé."""

    conflicts = []

    for index, first in enumerate(memories):
        first_key = first.get("key")
        first_value = first.get("value")

        if not first_key or not isinstance(first_value, str):
            continue

        for second in memories[index + 1:]:
            second_key = second.get("key")
            second_value = second.get("value")

            if first_key != second_key:
                continue

            if not isinstance(second_value, str):
                continue

            if (
                normalize_memory_text(first_value)
                == normalize_memory_text(second_value)
            ):
                continue

            conflicts.append({
                "key": first_key,
                "first": dict(first),
                "second": dict(second),
                "status": "potential_conflict",
            })

    return conflicts