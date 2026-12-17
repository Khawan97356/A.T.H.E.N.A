from app.services.agents.agent_manager import AgentManager
from app.services.agents.memory_agent import MemoryAgent
from app.services.agents.planner_agent import PlannerAgent
from app.services.agents.search_agent import SearchAgent
from app.services.agents import memory_agent as memory_agent_module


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


def test_manager_plan():
    plan = AgentManager().make_plan("Déployer ATHENA")

    assert plan["goal"] == "Déployer ATHENA"
    assert len(plan["steps"]) > 0


def test_manager_get_inconnu():
    assert AgentManager().get("inconnu") is None


def test_planner_agent():
    assert PlannerAgent().execute("Objectif")["goal"] == "Objectif"


def test_search_agent():
    assert SearchAgent().execute("test") == {"results": []}
