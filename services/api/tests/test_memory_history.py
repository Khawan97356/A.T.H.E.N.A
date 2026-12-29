from unittest.mock import MagicMock

from app.services import memory_history


def test_get_memory_changes(monkeypatch):
    fake_engine = MagicMock()
    fake_conn = fake_engine.connect.return_value.__enter__.return_value

    fake_conn.execute.return_value.mappings.return_value.all.return_value = [
        {
            "id": 1,
            "memory_key": "city",
            "old_value": "Kourou",
            "new_value": "Cayenne",
            "changed_at": "2026-06-01",
        }
    ]

    monkeypatch.setattr(memory_history, "engine", fake_engine)

    result = memory_history.get_memory_changes("city")

    assert len(result) == 1
    assert result[0]["old_value"] == "Kourou"
    assert result[0]["new_value"] == "Cayenne"


def test_get_memory_changes_empty_key():
    assert memory_history.get_memory_changes("") == []


def test_get_memory_changes_invalid_limit():
    assert memory_history.get_memory_changes("city", limit=0) == []

def test_reconstruct_memory_evolution(monkeypatch):
    changes = [
        {
            "old_value": "v0.6",
            "new_value": "v0.7",
            "changed_at": "2026-01-01",
        },
        {
            "old_value": "v0.7",
            "new_value": "v0.8",
            "changed_at": "2026-02-01",
        },
    ]

    monkeypatch.setattr(
        memory_history,
        "get_memory_changes",
        lambda key, limit=50: changes,
    )

    result = memory_history.reconstruct_memory_evolution("project_version")

    assert len(result) == 3
    assert [item["value"] for item in result] == [
        "v0.6",
        "v0.7",
        "v0.8",
    ]


def test_reconstruct_memory_evolution_empty(monkeypatch):
    monkeypatch.setattr(
        memory_history,
        "get_memory_changes",
        lambda key, limit=50: [],
    )

    assert memory_history.reconstruct_memory_evolution("unknown") == []

def test_summarize_memory_evolution(monkeypatch):
    changes = [
        {
            "old_value": "v0.6",
            "new_value": "v0.7",
        },
        {
            "old_value": "v0.7",
            "new_value": "v0.8",
        },
    ]

    monkeypatch.setattr(
        memory_history,
        "get_memory_changes_with_status",
        lambda key, limit=50: {
            "changes": changes,
            "is_partial": False,
        },
    )

    result = memory_history.summarize_memory_evolution(
        "project_version"
    )

    assert result == (
        "Historique de project_version : "
        "v0.6 → v0.7 → v0.8."
    )


def test_summarize_memory_evolution_empty(monkeypatch):
    monkeypatch.setattr(
        memory_history,
        "get_memory_changes_with_status",
        lambda key, limit=50: {
            "changes": [],
            "is_partial": False,
        },
    )

    result = memory_history.summarize_memory_evolution("unknown")

    assert result == "Aucun historique disponible pour unknown."

def test_is_history_question():
    assert memory_history.is_history_question(
        "Comment mon projet ATHENA a évolué ?"
    )

    assert memory_history.is_history_question(
        "Quelle était mon ancienne configuration ?"
    )


def test_is_not_history_question():
    assert not memory_history.is_history_question(
        "Bonjour ATHENA"
    )

    assert not memory_history.is_history_question(
        "Quel temps fait-il aujourd'hui ?"
    )

def test_build_historical_context(monkeypatch):
    monkeypatch.setattr(
        memory_history,
        "summarize_memory_evolution",
        lambda key: f"Historique de {key} : v0.7 → v0.8.",
    )

    result = memory_history.build_historical_context(
        "Comment mon projet ATHENA a évolué ?"
    )

    assert "project_name" in result
    assert "v0.7 → v0.8" in result


def test_build_historical_context_normal_question(monkeypatch):
    def fail_if_called(key):
        raise AssertionError("Historique consulté inutilement")

    monkeypatch.setattr(
        memory_history,
        "summarize_memory_evolution",
        fail_if_called,
    )

    result = memory_history.build_historical_context(
        "Bonjour ATHENA"
    )

    assert result == ""

def test_memory_changes_with_status_partial(monkeypatch):
    fake_changes = [
        {"id": 1},
        {"id": 2},
        {"id": 3},
    ]

    monkeypatch.setattr(
        memory_history,
        "get_memory_changes",
        lambda key, limit=50: fake_changes,
    )

    result = memory_history.get_memory_changes_with_status(
        "project_name",
        limit=2,
    )

    assert result["is_partial"] is True
    assert len(result["changes"]) == 2


def test_memory_changes_with_status_complete(monkeypatch):
    fake_changes = [
        {"id": 1},
        {"id": 2},
    ]

    monkeypatch.setattr(
        memory_history,
        "get_memory_changes",
        lambda key, limit=50: fake_changes,
    )

    result = memory_history.get_memory_changes_with_status(
        "project_name",
        limit=2,
    )

    assert result["is_partial"] is False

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