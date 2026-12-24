"""Tests unitaires des nouveaux outils fichiers, apps, sécurité et actions."""

from types import SimpleNamespace
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import brain, main as main_module
from app.services.tools import apps_tool, files_tool, security
from app.services.tools.base import BaseTool, PermissionLevel
from app.services.tools.manager import ToolManager
from app.services.tools.registry import tool_manager

client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)


def test_new_tools_are_registered():
    names = set(tool_manager.list_tools())
    assert {
        "search_files",
        "read_document",
        "create_folder",
        "create_file",
        "organize_files",
        "open_app",
    } <= names


def test_path_traversal_and_symlink_escape_rejected(tmp_path, monkeypatch):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("top secret", encoding="utf-8")

    escape_link = allowed / "escape.txt"
    escape_link.symlink_to(secret)

    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    with pytest.raises(ValueError, match="hors des dossiers autorisés"):
        security.resolve_allowed_path("../outside/secret.txt")

    with pytest.raises(ValueError, match="hors des dossiers autorisés"):
        security.resolve_allowed_path(str(secret))

    with pytest.raises(ValueError, match="hors des dossiers autorisés"):
        security.resolve_allowed_path("escape.txt")


def test_search_files_and_read_document(tmp_path, monkeypatch):
    allowed = tmp_path / "docs"
    allowed.mkdir()
    note = allowed / "projet.md"
    note.write_text("ATHENA utilise PostgreSQL et Qdrant.", encoding="utf-8")
    exe = allowed / "script.bin"
    exe.write_bytes(b"\x00\x01\x02")

    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    by_name = files_tool.SearchFilesTool().execute(query="projet")
    assert by_name["success"] is True
    assert by_name["count"] == 1
    assert by_name["results"][0]["name"] == "projet.md"

    by_content = files_tool.SearchFilesTool().execute(
        query="postgresql",
        include_content=True,
    )
    assert by_content["count"] == 1
    assert by_content["results"][0]["match"] == "content"

    doc = files_tool.ReadDocumentTool().execute(path="projet.md")
    assert doc["success"] is True
    assert "Qdrant" in doc["content"]

    with pytest.raises(ValueError, match="Extension non autorisée"):
        files_tool.ReadDocumentTool().execute(path="script.bin")


def test_create_folder_and_create_file(tmp_path, monkeypatch):
    allowed = tmp_path / "workspace"
    allowed.mkdir()
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    folder = files_tool.CreateFolderTool().execute(path="projets/athena")
    assert folder["success"] is True
    assert folder["created"] is True
    assert (allowed / "projets" / "athena").is_dir()

    created = files_tool.CreateFileTool().execute(
        path="projets/athena/notes.txt",
        content="Bonjour ATHENA",
    )
    assert created["success"] is True
    assert (allowed / "projets" / "athena" / "notes.txt").read_text(encoding="utf-8") == "Bonjour ATHENA"

    with pytest.raises(ValueError, match="existe déjà"):
        files_tool.CreateFileTool().execute(
            path="projets/athena/notes.txt",
            content="Écrasement",
        )

    overwritten = files_tool.CreateFileTool().execute(
        path="projets/athena/notes.txt",
        content="Nouveau contenu",
        overwrite=True,
    )
    assert overwritten["overwritten"] is True


def test_organize_files_preview_and_apply(tmp_path, monkeypatch):
    allowed = tmp_path / "workspace"
    allowed.mkdir()
    source_file = allowed / "rapport.txt"
    source_file.write_text("contenu", encoding="utf-8")
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    ops = [
        {"action": "mkdir", "destination": "archives"},
        {"action": "move", "source": "rapport.txt", "destination": "archives/rapport_2026.txt"},
    ]

    preview = files_tool.OrganizeFilesTool().execute(operations=ops, dry_run=True)
    assert preview["success"] is True
    assert preview["dry_run"] is True
    assert preview["planned_count"] == 2
    assert source_file.exists()

    applied = files_tool.OrganizeFilesTool().execute(operations=ops, dry_run=False)
    assert applied["success"] is True
    assert applied["applied_count"] == 2
    assert not source_file.exists()
    assert (allowed / "archives" / "rapport_2026.txt").exists()


def test_open_app_whitelist_and_no_shell(monkeypatch):
    monkeypatch.setenv("ATHENA_ALLOWED_APPS", json.dumps({"demo": ["demo-bin"]}))
    monkeypatch.setattr(apps_tool.shutil, "which", lambda name: "/usr/bin/demo-bin")

    launched = {}

    class DummyProcess:
        pid = 4242

    def fake_popen(cmd, **kwargs):
        launched["cmd"] = cmd
        launched["kwargs"] = kwargs
        return DummyProcess()

    monkeypatch.setattr(apps_tool.subprocess, "Popen", fake_popen)

    result = apps_tool.OpenAppTool().execute(app="demo")
    assert result == {"success": True, "app": "demo", "pid": 4242}
    assert launched["cmd"] == ["/usr/bin/demo-bin"]
    assert launched["kwargs"]["shell"] is False

    with pytest.raises(ValueError, match="non autorisée"):
        apps_tool.OpenAppTool().execute(app="rm")


def test_tool_manager_audit_logger():
    records = []

    class WriteDummy(BaseTool):

        @property
        def name(self) -> str:
            return "write_dummy"

        @property
        def permission(self) -> PermissionLevel:
            return PermissionLevel.WRITE

        def execute(self, **kwargs) -> dict:
            raise AssertionError(
                "Une écriture bloquée ne doit pas être exécutée."
            )

    class ReadDummy(BaseTool):

        @property
        def name(self) -> str:
            return "read_dummy"

        @property
        def permission(self) -> PermissionLevel:
            return PermissionLevel.READ

        def execute(self, fail: bool = False, **kwargs) -> dict:
            return {"success": not fail, "error": "boom" if fail else None}

    manager = ToolManager(
        audit_logger=lambda **entry: records.append(entry)
    )

    manager.register(WriteDummy())
    manager.register(ReadDummy())

    with pytest.raises(PermissionError):
        manager.execute(
            "write_dummy",
            approved=True,
        )

    manager.execute("read_dummy", pending_action_id=7)
    manager.execute("read_dummy", fail=True)

    assert [r["status"] for r in records] == ["denied", "executed", "failed"]
    assert records[1]["pending_action_id"] == 7


def test_brain_queues_write_tool_without_executing(monkeypatch):
    monkeypatch.setattr(brain, "build_user_context", lambda: "")
    monkeypatch.setattr(brain, "get_semantic_context", lambda message, limit: "")
    monkeypatch.setattr(brain, "get_recent_conversations", lambda limit: [])
    monkeypatch.setattr(brain, "save_conversation", lambda message, response: None)
    monkeypatch.setattr(brain, "store_memory", lambda text: None)

    created_pending = []
    audit_entries = []

    monkeypatch.setattr(
        brain,
        "create_pending_action",
        lambda **kwargs: (
            created_pending.append(kwargs)
            or {"id": 99, **kwargs, "status": "pending"}
        ),
    )
    monkeypatch.setattr(
        brain,
        "log_action",
        lambda **kwargs: audit_entries.append(kwargs),
    )

    calls = []

    def fake_chat(model, messages, options, tools=None, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return SimpleNamespace(
                message=SimpleNamespace(
                    content="",
                    tool_calls=[
                        SimpleNamespace(
                            function=SimpleNamespace(
                                name="create_folder",
                                arguments={"path": "notes"},
                            )
                        )
                    ],
                )
            )

        tool_msg = next(m for m in messages if m.get("role") == "tool")
        payload = json.loads(tool_msg["content"])
        assert payload["pending_approval"] is True
        assert payload["action_id"] == 99

        return SimpleNamespace(
            message=SimpleNamespace(
                content="J'ai mis la création du dossier en attente de ta validation.",
                tool_calls=[],
            )
        )

    monkeypatch.setattr(brain, "chat", fake_chat)

    answer = brain.ask_athena("Crée un dossier notes")
    assert "validation" in answer
    assert len(created_pending) == 1
    assert created_pending[0]["tool_name"] == "create_folder"
    assert audit_entries[0]["status"] == "pending"


def test_actions_api_workflow(tmp_path, monkeypatch):
    allowed = tmp_path / "workspace"
    allowed.mkdir()
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))

    store: dict[int, dict] = {}
    logs: list[dict] = []

    def fake_audit(**entry):
        logs.append(entry)
        return {"id": len(logs)}

    def fake_create_pending(
        tool_name,
        permission,
        arguments=None,
        reason="",
        source="api",
        requested_by=None,
    ):
        action_id = len(store) + 1
        row = {
            "id": action_id,
            "tool_name": tool_name,
            "permission": permission,
            "arguments": arguments or {},
            "reason": reason,
            "source": source,
            "requested_by": str(requested_by) if requested_by else None,
            "decided_by": None,
            "status": "pending",
            "result": None,
            "error": None,
            "created_at": "2026-12-20T16:00:00+00:00",
            "decided_at": None,
            "executed_at": None,
        }
        store[action_id] = row
        return dict(row)

    def fake_claim(action_id, decided_by=None):
        row = store.get(action_id)
        if not row or row["status"] != "pending":
            return None
        row["status"] = "executing"
        row["decided_by"] = str(decided_by) if decided_by else None
        return dict(row)

    def fake_reject(action_id, reason="", decided_by=None):
        row = store.get(action_id)
        if not row or row["status"] != "pending":
            return None
        row["status"] = "rejected"
        row["error"] = reason
        row["decided_by"] = str(decided_by) if decided_by else None
        return dict(row)

    def fake_finalize(action_id, status, result=None, error=None):
        row = store[action_id]
        row["status"] = status
        row["result"] = result
        row["error"] = error
        return dict(row)

    monkeypatch.setattr(main_module, "create_pending_action", fake_create_pending)
    monkeypatch.setattr(main_module, "list_pending_actions", lambda status=None, limit=50: [
        dict(r) for r in store.values() if status is None or r["status"] == status
    ])
    monkeypatch.setattr(main_module, "get_pending_action", lambda action_id: store.get(action_id))
    monkeypatch.setattr(main_module, "claim_pending_action", fake_claim)
    monkeypatch.setattr(main_module, "reject_pending_action", fake_reject)
    monkeypatch.setattr(main_module, "finalize_pending_action", fake_finalize)
    monkeypatch.setattr(main_module, "log_action", lambda **entry: logs.append(entry))
    monkeypatch.setattr(main_module.tool_manager, "audit_logger", fake_audit)
    monkeypatch.setattr(main_module.tool_manager, "allow_write", True)
    monkeypatch.setattr(main_module, "list_action_logs", lambda limit=50, tool_name=None, status=None: logs)

    client = TestClient(
        app,
        headers={"Authorization": "Bearer athena-test-token-local"},
    )

    cfg = client.get("/tools/config")
    assert cfg.status_code == 200
    assert str(allowed) in cfg.json()["allowed_dirs"]

    req = client.post(
        "/actions/request",
        json={
            "tool_name": "create_folder",
            "arguments": {"path": "valide"},
            "reason": "test",
        },
    )
    assert req.status_code == 201
    action_id = req.json()["id"]

    pending = client.get("/actions/pending?status=pending")
    assert pending.status_code == 200
    assert len(pending.json()["actions"]) == 1

    approved = client.post(f"/actions/{action_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["action"]["status"] == "executed"
    assert (allowed / "valide").is_dir()

    # Une deuxième tentative est refusée (409).
    again = client.post(f"/actions/{action_id}/approve")
    assert again.status_code == 409

    # Test reject.
    req2 = client.post(
        "/actions/request",
        json={"tool_name": "create_folder", "arguments": {"path": "refuse"}},
    )
    action_id_2 = req2.json()["id"]
    rejected = client.post(
        f"/actions/{action_id_2}/reject",
        json={"reason": "non"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["action"]["status"] == "rejected"
    assert not (allowed / "refuse").exists()

    history = client.get("/actions/logs")
    assert history.status_code == 200
    assert len(history.json()["logs"]) >= 3
