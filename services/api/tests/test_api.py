import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services import main as main_module
from app.services.agents import planner_agent as planner_agent_module
from app.services.tools.base import BaseTool, PermissionLevel

client = TestClient(app, headers={"Authorization": "Bearer athena-test-token-local",})


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "ATHENA online"


def test_agents_liste():
    response = client.get("/agents")

    assert response.status_code == 200

    names = {
        agent["name"]
        for agent in response.json()["agents"]
    }

    assert names == {
        "memory_agent",
        "planner_agent",
        "search_agent",
    }


def test_plan(monkeypatch):
    def fake_chat(**kwargs):
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps({
                    "goal": "Apprendre Rust",
                    "steps": ["Installer rustup", "Lire le Rust Book"],
                })
            )
        )

    monkeypatch.setattr(planner_agent_module.client, "chat", fake_chat)

    response = client.post("/plan", json={"goal": "Apprendre Rust"})

    assert response.status_code == 200

    data = response.json()

    assert data["goal"] == "Apprendre Rust"
    assert len(data["steps"]) == 2


def test_plan_vide_refuse():
    response = client.post("/plan", json={"goal": ""})

    assert response.status_code == 422


def test_create_plan_avec_etapes_sans_qwen(monkeypatch):
    saved = {}

    def fake_save_plan(goal, steps):
        saved["goal"] = goal
        saved["steps"] = steps
        return 12

    monkeypatch.setattr(main_module, "save_plan", fake_save_plan)
    monkeypatch.setattr(
        main_module,
        "get_plan",
        lambda plan_id: {
            "id": plan_id,
            "goal": saved["goal"],
            "status": "active",
            "created_at": None,
            "steps": [
                {
                    "id": index + 1,
                    "position": index + 1,
                    "description": step,
                    "completed": False,
                }
                for index, step in enumerate(saved["steps"])
            ],
        },
    )

    def boom(goal):
        raise AssertionError("Qwen ne doit pas être appelé")

    monkeypatch.setattr(main_module.agent_manager, "make_plan", boom)

    response = client.post(
        "/plans",
        json={
            "goal": "Apprendre Rust",
            "steps": [" Installer rustup ", "Lire le Rust Book"],
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 12
    assert data["goal"] == "Apprendre Rust"
    assert [step["description"] for step in data["steps"]] == [
        "Installer rustup",
        "Lire le Rust Book",
    ]


def test_create_plan_etape_vide_refusee():
    response = client.post(
        "/plans",
        json={"goal": "Apprendre Rust", "steps": ["   "]},
    )

    assert response.status_code == 422


def test_create_plan_sans_etapes_appelle_qwen(monkeypatch):
    monkeypatch.setattr(
        main_module.agent_manager,
        "make_plan",
        lambda goal: {"goal": goal, "steps": ["Étape A"]},
    )
    monkeypatch.setattr(
        main_module,
        "save_plan",
        lambda goal, steps: 7,
    )
    monkeypatch.setattr(
        main_module,
        "get_plan",
        lambda plan_id: {"id": plan_id, "goal": "Apprendre Rust"},
    )

    response = client.post("/plans", json={"goal": "Apprendre Rust"})

    assert response.status_code == 201
    assert response.json()["id"] == 7


def test_run_agent_inconnu():
    response = client.post(
        "/agents/inconnu/run",
        json={"input": "test"},
    )

    assert response.status_code == 404


def test_run_memory_agent(monkeypatch):
    monkeypatch.setattr(
        main_module.agent_manager.memory_agent,
        "execute",
        lambda query: {
            "memories": [
                {"key": "user_name", "value": "Khawan"},
            ]
        },
    )

    response = client.post(
        "/agents/memory_agent/run",
        json={"input": "nom"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["agent"] == "memory_agent"
    assert data["result"]["memories"][0]["value"] == "Khawan"


def test_run_agent_en_erreur(monkeypatch):
    def boom(query):
        raise RuntimeError("base indisponible")

    monkeypatch.setattr(
        main_module.agent_manager.memory_agent,
        "execute",
        boom,
    )

    response = client.post(
        "/agents/memory_agent/run",
        json={"input": "nom"},
    )

    assert response.status_code == 503


def test_health(monkeypatch):
    monkeypatch.setattr(main_module, "check_database", lambda: True)
    monkeypatch.setattr(main_module, "check_ollama", lambda: False)
    monkeypatch.setattr(main_module, "check_qdrant", lambda: False)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "database": True,
        "ollama": False,
        "qdrant": False,
    }


def test_create_memory_valide(monkeypatch):
    saved = {}

    monkeypatch.setattr(
        main_module,
        "save_memory",
        lambda key, value: saved.update({key: value}),
    )

    response = client.post(
        "/memories",
        json={"key": "user_name", "value": "Khawan"},
    )

    assert response.status_code == 200
    assert saved == {"user_name": "Khawan"}


def test_create_memory_cle_invalide():
    response = client.post(
        "/memories",
        json={"key": "Mon Nom!", "value": "Khawan"},
    )

    assert response.status_code == 422


def test_search_memories(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "search_memories",
        lambda query, limit: [("location", "Kourou")],
    )

    response = client.get("/memories/search?q=kou")

    assert response.status_code == 200
    assert response.json()["memories"] == [
        {"key": "location", "value": "Kourou"},
    ]


def test_search_semantic_memories(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "search_semantic_memories",
        lambda query, limit: [
            {"text": "Khawan développe ATHENA.", "score": 0.82},
        ],
    )

    response = client.get("/memories/semantic?q=mes+projets&limit=3")

    assert response.status_code == 200
    assert response.json()["memories"] == [
        {"text": "Khawan développe ATHENA.", "score": 0.82},
    ]


def test_search_semantic_memories_indisponible(monkeypatch):
    def boom(query, limit):
        raise RuntimeError("Qdrant éteint")

    monkeypatch.setattr(main_module, "search_semantic_memories", boom)

    response = client.get("/memories/semantic?q=mes+projets")

    assert response.status_code == 503


def test_search_semantic_memories_question_vide():
    response = client.get("/memories/semantic?q=")

    assert response.status_code == 422


def test_run_search_agent():
    response = client.post(
        "/agents/search_agent/run",
        json={"input": "qdrant"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["agent"] == "search_agent"
    assert len(data["result"]["results"]) > 0


def test_conversations(monkeypatch):
    class Row:
        pass

    monkeypatch.setattr(
        main_module,
        "get_conversations",
        lambda limit: [("Bonjour", "Salut", None)],
    )

    response = client.get("/conversations")

    assert response.status_code == 200
    assert response.json()["conversations"] == [
        {"message": "Bonjour", "response": "Salut", "created_at": None},
    ]


def test_list_tools():
    response = client.get("/tools")

    assert response.status_code == 200
    data = response.json()

    assert "system_info" in data["tools"]
    assert "current_datetime" in data["tools"]
    assert "search_memories" in data["tools"]
    assert "search_docs" in data["tools"]
    assert len(data["details"]) == len(data["tools"])
    assert all(
        {"name", "description", "permission", "parameters"} <= set(item.keys())
        for item in data["details"]
    )


def test_tools_system():
    response = client.get("/tools/system")

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "system" in data


def test_execute_tool_success():
    response = client.post(
        "/tools/current_datetime/execute",
        json={"arguments": {}},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["tool"] == "current_datetime"
    assert data["result"]["success"] is True
    assert "iso" in data["result"]


def test_execute_tool_unknown():
    response = client.post(
        "/tools/inconnu/execute",
        json={"arguments": {}},
    )

    assert response.status_code == 404


def test_execute_tool_invalid_arguments():
    response = client.post(
        "/tools/search_docs/execute",
        json={"arguments": {"query": "   "}},
    )

    assert response.status_code == 422


def test_execute_sensitive_tool_denied(monkeypatch):
    class TempSensitiveTool(BaseTool):
        @property
        def name(self) -> str:
            return "temp_sensitive"

        @property
        def permission(self) -> PermissionLevel:
            return PermissionLevel.SENSITIVE

        def execute(self, **kwargs) -> dict:
            return {"success": True}

    monkeypatch.setitem(
        main_module.tool_manager.tools,
        "temp_sensitive",
        TempSensitiveTool(),
    )
    monkeypatch.setattr(main_module.tool_manager, "audit_logger", None)

    denied = client.post(
        "/tools/temp_sensitive/execute",
        json={"arguments": {}, "approved": False},
    )
    assert denied.status_code == 403

    allowed = client.post(
        "/tools/temp_sensitive/execute",
        json={"arguments": {}, "approved": True},
    )
    assert allowed.status_code == 403


def test_chat_stream_sse(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "ask_athena_stream",
        lambda message, session_id=None: iter([
            {"type": "delta", "content": "Bonjour "},
            {"type": "delta", "content": "Khawan"},
            {"type": "done", "response": "Bonjour Khawan"},
        ]),
    )
    monkeypatch.setattr(main_module, "remember", lambda message: {})

    response = client.post(
        "/chat/stream",
        json={"message": "Salut"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = [
        json.loads(line.removeprefix("data:").strip())
        for line in response.text.splitlines()
        if line.startswith("data:")
    ]
    assert events == [
        {"type": "delta", "content": "Bonjour "},
        {"type": "delta", "content": "Khawan"},
        {"type": "done", "response": "Bonjour Khawan"},
    ]
