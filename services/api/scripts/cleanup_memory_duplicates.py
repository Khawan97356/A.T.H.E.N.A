"""Nettoyage contrôlé des doublons exacts Qdrant."""

import uuid
from collections import defaultdict

from qdrant_client.models import PointIdsList

from app.services.vector_store import client, COLLECTION_NAME


def normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def find_duplicates():
    groups = defaultdict(list)
    offset = None

    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )

        for point in points:
            text = (point.payload or {}).get("text")

            if not isinstance(text, str) or not text.strip():
                continue

            groups[normalize_text(text)].append(point.id)

        if offset is None:
            break

    to_delete = []

    for text, ids in groups.items():
        if len(ids) < 2:
            continue

        preferred_id = str(
            uuid.uuid5(uuid.NAMESPACE_URL, text)
        )

        keeper = next(
            (point_id for point_id in ids if str(point_id) == preferred_id),
            ids[0],
        )

        to_delete.extend(
            point_id for point_id in ids
            if point_id != keeper
        )

    return to_delete


def main():
    ids = find_duplicates()

    print(f"Points redondants détectés : {len(ids)}")

    if not ids:
        return

    print("Identifiants concernés :")
    for point_id in ids:
        print(f" - {point_id}")

    answer = input(
        "\nSupprimer ces doublons ? Tape OUI : "
    )

    if answer != "OUI":
        print("Nettoyage annulé.")
        return

    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=PointIdsList(points=ids),
        wait=True,
    )

    print("Nettoyage terminé.")


if __name__ == "__main__":
    main()