"""Classement des souvenirs ATHENA selon leur pertinence."""

from datetime import datetime, timezone


def parse_datetime(value: str | None) -> datetime | None:
    """Convertit une date ISO en datetime UTC."""

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def rank_memories(
    memories: list[dict],
    *,
    now: datetime | None = None,
) -> list[dict]:
    """Classe les souvenirs sans modifier les données originales."""

    current_time = now or datetime.now(timezone.utc)

    ranked = []

    for memory in memories:
        item = dict(memory)

        semantic_score = float(item.get("score") or 0.0)

        updated_at = parse_datetime(
            item.get("updated_at")
            or item.get("created_at")
        )

        last_accessed_at = parse_datetime(
            item.get("last_accessed_at")
        )

        recency_score = 0.0

        if updated_at:
            days = max(
                0,
                (current_time - updated_at).total_seconds() / 86400,
            )
            recency_score = 1 / (1 + days / 30)

        access_score = 0.0

        if last_accessed_at:
            days = max(
                0,
                (current_time - last_accessed_at).total_seconds() / 86400,
            )
            access_score = 1 / (1 + days / 30)

        source_score = 0.0

        if (
            item.get("source") == "user"
            and item.get("memory_type") == "user_statement"
        ):
            source_score = 1.0

        item["ranking_score"] = (
            0.80 * semantic_score
            + 0.15 * recency_score
            + 0.05 * access_score
            + 0.05 * source_score
        )

        ranked.append(item)

    return sorted(
        ranked,
        key=lambda item: item["ranking_score"],
        reverse=True,
    )