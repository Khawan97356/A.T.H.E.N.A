import json
from types import SimpleNamespace

from app.services.agents.agent_manager import AgentManager
from app.services.agents.memory_agent import MemoryAgent
from app.services.agents.planner_agent import PlannerAgent
from app.services.agents.search_agent import SearchAgent
from app.services.agents import memory_agent as memory_agent_module
from app.services.agents import planner_agent as planner_agent_module


def test_memory_agent_filtre(monkeypatch):
    monkeypatch.setattr(
        memory_agent_module,
        "get_memories",
        lambda limit: [
            ("user_name", "Khawan"),
            ("location", "Kourou"),
        ],
    )

    result = MemoryAgent().execute("kourou")

    assert result == {
        "memories": [
            {"key": "location", "value": "Kourou"},
        ]
    }


def test_memory_agent_sans_filtre(monkeypatch):
    monkeypatch.setattr(
        memory_agent_module,
        "get_memories",
        lambda limit: [
            ("user_name", "Khawan"),
            ("location", "Kourou"),
        ],
    )

    result = MemoryAgent().execute("")

    assert len(result["memories"]) == 2


def test_manager_liste_les_agents():
    names = {
        agent["name"]
        for agent in AgentManager().list_agents()
    }

    assert names == {
        "memory_agent",
        "planner_agent",
        "search_agent",
    }


def test_manager_plan(monkeypatch):
    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps({
                    "goal": "Déployer ATHENA",
                    "steps": ["Configurer l'environnement", "Démarrer l'API"],
                })
            )
        )

    monkeypatch.setattr(planner_agent_module.client, "chat", fake_chat)

    plan = AgentManager().make_plan("Déployer ATHENA")

    assert plan["goal"] == "Déployer ATHENA"
    assert len(plan["steps"]) == 2


def test_manager_get_inconnu():
    assert AgentManager().get("inconnu") is None


def test_planner_agent(monkeypatch):
    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps({
                    "goal": "Objectif",
                    "steps": ["Étape 1"],
                })
            )
        )

    monkeypatch.setattr(planner_agent_module.client, "chat", fake_chat)

    assert PlannerAgent().execute("Objectif")["goal"] == "Objectif"


def test_search_agent_trouve_la_bonne_section(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()

    (tmp_path / "README.md").write_text(
        "# Projet\n\nATHENA est un assistant local.\n",
        encoding="utf-8",
    )
    (docs / "guide.md").write_text(
        "# Installation\n\nLancer docker compose up.\n\n"
        "## Qdrant\n\nLa mémoire sémantique utilise Qdrant.\n",
        encoding="utf-8",
    )

    result = SearchAgent(docs_dir=docs).execute("mémoire qdrant")

    assert result["query"] == "mémoire qdrant"
    assert result["results"][0]["source"] == "docs/guide.md"
    assert result["results"][0]["title"] == "Qdrant"
    assert "Qdrant" in result["results"][0]["snippet"]
    assert all(item["source"] != "README.md" for item in result["results"])


def test_search_agent_sans_resultat(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text("# Titre\n\nRien ici.\n", encoding="utf-8")

    assert SearchAgent(docs_dir=docs).execute("introuvable") == {
        "query": "introuvable",
        "results": [],
    }


def test_search_agent_requete_vide(tmp_path):
    assert SearchAgent(docs_dir=tmp_path / "docs").execute("   ")["results"] == []


def test_search_agent_documentation_du_depot():
    result = SearchAgent().execute("qdrant")

    assert len(result["results"]) > 0
    assert any(item["source"].startswith("docs/") for item in result["results"])
