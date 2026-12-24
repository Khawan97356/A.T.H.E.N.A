"""Audit en lecture seule des doublons exacts dans Qdrant."""

from collections import defaultdict

from app.services.vector_store import client, COLLECTION_NAME


def normalize_text(text: str) -> str:
    """Normalise le texte pour comparer les souvenirs."""
    return " ".join(text.casefold().split())


def audit_duplicates():
    memories = defaultdict(list)
    offset = None
    total = 0

    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )

        for point in points:
            payload = point.payload or {}
            text = payload.get("text")

            if not isinstance(text, str) or not text.strip():
                continue

            normalized = normalize_text(text)

            memories[normalized].append(str(point.id))
            total += 1

        if offset is None:
            break

    duplicate_groups = {
        text: ids
        for text, ids in memories.items()
        if len(ids) > 1
    }

    print(f"Souvenirs analysés : {total}")
    print(f"Groupes de doublons : {len(duplicate_groups)}")

    for text, ids in duplicate_groups.items():
        print()
        print(f"Souvenir : {text[:120]}")
        print(f"Occurrences : {len(ids)}")
        print(f"IDs : {ids}")


if __name__ == "__main__":
    audit_duplicates()