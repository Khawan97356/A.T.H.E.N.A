import json
import sys

import pytest

from app.services.tools import security as security_module
from app.services.tools.base import PermissionLevel
from app.services.tools.command_tool import RunCommandTool
from app.services.tools.manager import ToolManager
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(
    app,
    headers={"Authorization": "Bearer athena-test-token-local"},
)

def _env_commande(monkeypatch, tmp_path, script="print('bonjour')"):
    allowed = tmp_path / "workspace"
    allowed.mkdir(exist_ok=True)
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(allowed))
    monkeypatch.setenv(
        "ATHENA_ALLOWED_COMMANDS",
        json.dumps({"bonjour": [sys.executable, "-c", script]}),
    )
    return allowed


def test_aucune_commande_autorisee_par_defaut(monkeypatch, tmp_path):
    monkeypatch.delenv("ATHENA_ALLOWED_COMMANDS", raising=False)
    monkeypatch.setenv("ATHENA_ALLOWED_DIRS", str(tmp_path))

    with pytest.raises(ValueError, match="non autorisée"):
        RunCommandTool().execute(command="ls")


def test_liste_blanche_json_invalide(monkeypatch):
    monkeypatch.setenv("ATHENA_ALLOWED_COMMANDS", "pas du json")

    with pytest.raises(ValueError):
        security_module.get_allowed_commands()


def test_liste_blanche_parse_les_entrees(monkeypatch):
    monkeypatch.setenv(
        "ATHENA_ALLOWED_COMMANDS",
        json.dumps(
            {
                " Git Status ": ["git", "status"],
                "echo": "echo",
                "vide": [],
                "": ["ls"],
            }
        ),
    )

    commands = security_module.get_allowed_commands()

    assert commands == {
        "git status": ["git", "status"],
        "echo": ["echo"],
    }


def test_commande_autorisee_s_execute_dans_dossier_autorise(monkeypatch, tmp_path):
    allowed = _env_commande(monkeypatch, tmp_path)

    result = RunCommandTool().execute(command="bonjour", cwd=str(allowed))

    assert result["success"] is True
    assert result["returncode"] == 0
    assert "bonjour" in result["stdout"]
    assert result["cwd"] == str(allowed.resolve())


def test_commande_refusee_hors_liste_blanche(monkeypatch, tmp_path):
    _env_commande(monkeypatch, tmp_path)

    with pytest.raises(ValueError, match="non autorisée"):
        RunCommandTool().execute(command="rm -rf /")


def test_cwd_hors_dossiers_autorises_refuse(monkeypatch, tmp_path):
    _env_commande(monkeypatch, tmp_path)
    outside = tmp_path / "ailleurs"
    outside.mkdir()

    with pytest.raises(ValueError, match="hors des dossiers autorisés"):
        RunCommandTool().execute(command="bonjour", cwd=str(outside))


def test_cwd_absent_utilise_le_premier_dossier_autorise(monkeypatch, tmp_path):
    allowed = _env_commande(monkeypatch, tmp_path)

    result = RunCommandTool().execute(command="bonjour")

    assert result["success"] is True
    assert result["cwd"] == str(allowed.resolve())


def test_code_de_sortie_non_nul_renvoie_echec(monkeypatch, tmp_path):
    _env_commande(monkeypatch, tmp_path, script="raise SystemExit(2)")

    result = RunCommandTool().execute(command="bonjour")

    assert result["success"] is False
    assert result["returncode"] == 2
    assert "Code de sortie 2" in result["error"]


def test_delai_commande_borne(monkeypatch):
    monkeypatch.setenv("ATHENA_COMMAND_TIMEOUT", "0")
    assert security_module.get_command_timeout() == 1

    monkeypatch.setenv("ATHENA_COMMAND_TIMEOUT", "500")
    assert security_module.get_command_timeout() == 60

    monkeypatch.setenv("ATHENA_COMMAND_TIMEOUT", "abc")
    assert security_module.get_command_timeout() == 10


def test_run_command_est_une_ecriture(monkeypatch, tmp_path):
    _env_commande(monkeypatch, tmp_path)

    tool = RunCommandTool()
    assert tool.permission == PermissionLevel.WRITE

    manager = ToolManager(audit_logger=lambda **entry: {"id": 1}, allow_write=True)
    manager.register(tool)

    # Sans chaîne d'approbation : refusé.
    with pytest.raises(PermissionError):
        manager.execute("run_command", approved=True, command="bonjour")

    # Avec la chaîne d'approbation : autorisé.
    result = manager.execute(
        "run_command",
        approved=True,
        source="approved_action",
        pending_action_id=3,
        command="bonjour",
    )
    assert result["success"] is True


def test_allowed_commands_dans_tools_config(monkeypatch):
    monkeypatch.setenv(
        "ATHENA_ALLOWED_COMMANDS",
        json.dumps({"git status": ["git", "status"]}),
    )

    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(
        app,
        headers={"Authorization": "Bearer athena-test-token-local"},
    ).get("/tools/config")

    assert response.status_code == 200
    assert response.json()["allowed_commands"] == ["git status"]
