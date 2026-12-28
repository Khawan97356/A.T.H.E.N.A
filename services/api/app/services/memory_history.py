"""Consultation de l'historique des souvenirs ATHENA."""

from sqlalchemy import text

from app.database.connection import engine


def get_memory_changes(
    key: str,
    limit: int = 50,
) -> list[dict]:
    """Retourne les changements enregistrés pour une clé."""

    if not key or not key.strip():
        return []

    if limit <= 0:
        return []

    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT
                    id,
                    memory_key,
                    old_value,
                    new_value,
                    changed_at
                FROM memory_history
                WHERE memory_key = :key
                ORDER BY changed_at DESC, id DESC
                LIMIT :limit
            """),
            {
                "key": key,
                "limit": limit,
            },
        ).mappings().all()

    return list(reversed([dict(row) for row in rows]))

def reconstruct_memory_evolution(
    key: str,
    limit: int = 50,
) -> list[dict]:
    """Reconstruit les versions successives d'un souvenir."""

    changes = get_memory_changes(key, limit=limit)

    if not changes:
        return []

    evolution = []

    first = changes[0]

    evolution.append({
        "key": key,
        "value": first["old_value"],
        "changed_at": None,
        "status": "initial",
    })

    for change in changes:
        evolution.append({
            "key": key,
            "value": change["new_value"],
            "changed_at": change["changed_at"],
            "status": "updated",
        })

    return evolution

def summarize_memory_evolution(
    key: str,
    limit: int = 50,
) -> str:
    """Résume les changements connus et signale un historique partiel."""

    result = get_memory_changes_with_status(key, limit=limit)
    changes = result["changes"]

    if not changes:
        return f"Aucun historique disponible pour {key}."

    values = []

    if changes[0].get("old_value") is not None:
        values.append(str(changes[0]["old_value"]))

    for change in changes:
        if change.get("new_value") is not None:
            values.append(str(change["new_value"]))

    if not values:
        return f"Aucune valeur historique disponible pour {key}."

    summary = f"Historique de {key} : " + " → ".join(values) + "."

    if result["is_partial"]:
        summary += (
            " Attention : cet historique est partiel. "
            "Des changements plus anciens ne sont pas inclus."
        )

    return summary

def is_history_question(message: str) -> bool:
    """Détecte les questions qui concernent l'évolution des souvenirs."""

    if not message or not message.strip():
        return False

    normalized = message.casefold()

    keywords = (
        "avant",
        "auparavant",
        "ancien",
        "ancienne",
        "historique",
        "évolution",
        "évolué",
        "changé",
        "changement",
        "précédent",
        "précédente",
        "autrefois",
        "dans le passé",
    )

    return any(keyword in normalized for keyword in keywords)

def test_is_history_question():
    assert memory_history.is_history_question(
        "Comment mon projet ATHENA a évolué ?"
    )

    assert memory_history.is_history_question(
        "Quelle était mon ancienne configuration ?"
    )


def build_historical_context(message: str) -> str:
    """Construit un contexte historique ciblé pour ATHENA."""

    if not is_history_question(message):
        return ""

    normalized = message.casefold()

    key_keywords = {
        "project_name": ("projet", "athena"),
        "location": ("ville", "habite", "habitais", "déménagé", "localisation"),
        "preferred_language": ("langue", "parlais", "parler"),
        "user_name": ("nom", "appelais", "prénom"),
    }

    selected_keys = [
        key
        for key, keywords in key_keywords.items()
        if any(keyword in normalized for keyword in keywords)
    ]

    if not selected_keys:
        return ""

    summaries = []

    for key in selected_keys:
        summary = summarize_memory_evolution(key)

        if not summary.startswith("Aucun historique disponible"):
            summaries.append(summary)

    return "\n".join(summaries)

def get_memory_changes_with_status(
    key: str,
    limit: int = 50,
) -> dict:
    """Retourne les changements récents et détecte un historique partiel."""

    if not key or not key.strip() or limit <= 0:
        return {
            "changes": [],
            "is_partial": False,
        }

    # On récupère un changement supplémentaire pour détecter
    # si l'historique contient davantage d'éléments.
    changes = get_memory_changes(
        key,
        limit=limit + 1,
    )

    is_partial = len(changes) > limit

    return {
        "changes": changes[-limit:],
        "is_partial": is_partial,
    }

def test_summary_warns_when_history_is_partial(monkeypatch):
    monkeypatch.setattr(
        memory_history,
        "get_memory_changes_with_status",
        lambda key, limit=50: {
            "changes": [
                {
                    "old_value": "v0.7",
                    "new_value": "v0.8",
                }
            ],
            "is_partial": True,
        },
    )

    result = memory_history.summarize_memory_evolution("project_version")

    assert "v0.7 → v0.8" in result
    assert "historique est partiel" in result


def test_summary_without_partial_warning(monkeypatch):
    monkeypatch.setattr(
        memory_history,
        "get_memory_changes_with_status",
        lambda key, limit=50: {
            "changes": [
                {
                    "old_value": "v0.7",
                    "new_value": "v0.8",
                }
            ],
            "is_partial": False,
        },
    )

    result = memory_history.summarize_memory_evolution("project_version")

    assert "v0.7 → v0.8" in result
    assert "historique est partiel" not in result

