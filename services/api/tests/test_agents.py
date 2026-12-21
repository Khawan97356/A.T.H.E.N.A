import json
from types import SimpleNamespace

from app.services.agents.agent_manager import AgentManager
from app.services.agents.memory_agent import MemoryAgent
from app.services.agents.planner_agent import PlannerAgent
from app.services.agents.search_agent import SearchAgent
from app.services.agents import memory_agent as memory_agent_module
from app.services.agents import planner_agent as planner_agent_module
from app.services.agents import search_agent as search_agent_module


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


def test_recherche_web_desactivee_par_defaut(tmp_path, monkeypatch):
    monkeypatch.delenv("ATHENA_WEB_SEARCH_ENABLED", raising=False)

    def boom(query, limit=5):
        raise AssertionError("La recherche web ne doit pas être appelée")

    monkeypatch.setattr(search_agent_module, "web_search", boom)

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text(
        "# Qdrant\n\nLa mémoire utilise Qdrant.\n",
        encoding="utf-8",
    )

    result = SearchAgent(docs_dir=docs).execute("qdrant")

    assert result["results"]
    assert all(item["source"] != "web" for item in result["results"])


def test_recherche_web_activee_ajoute_les_resultats(tmp_path, monkeypatch):
    monkeypatch.setenv("ATHENA_WEB_SEARCH_ENABLED", "true")
    monkeypatch.setattr(
        search_agent_module,
        "web_search",
        lambda query, limit=5: [
            {
                "source": "web",
                "title": "Documentation Qdrant",
                "url": "https://qdrant.tech/documentation/",
                "snippet": "Recherche vectorielle open source.",
            }
        ],
    )

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text(
        "# Qdrant\n\nLa mémoire utilise Qdrant.\n",
        encoding="utf-8",
    )

    result = SearchAgent(docs_dir=docs).execute("qdrant")

    assert any(item["source"] == "web" for item in result["results"])
    web_item = next(
        item for item in result["results"] if item["source"] == "web"
    )
    assert web_item["url"] == "https://qdrant.tech/documentation/"


def test_recherche_web_en_echec_garde_le_local(tmp_path, monkeypatch):
    monkeypatch.setenv("ATHENA_WEB_SEARCH_ENABLED", "true")

    def boom(query, limit=5):
        raise RuntimeError("réseau coupé")

    monkeypatch.setattr(search_agent_module, "web_search", boom)

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text(
        "# Qdrant\n\nLa mémoire utilise Qdrant.\n",
        encoding="utf-8",
    )

    result = SearchAgent(docs_dir=docs).execute("qdrant")

    assert len(result["results"]) == 1
    assert result["results"][0]["source"] == "docs/guide.md"


def test_parse_web_results_extrait_titre_url_et_extrait():
    html_text = (
        '<div class="result">'
        '<a rel="nofollow" class="result__a" '
        'href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage&amp;rut=abc">'
        'Titre &amp; <b>exemple</b></a>'
        '<a class="result__snippet" href="#">Un extrait utile.</a>'
        '</div>'
        '<div class="result">'
        '<a rel="nofollow" class="result__a" '
        'href="https://second.example/">Deuxième</a>'
        '</div>'
    )

    results = search_agent_module.parse_web_results(html_text)

    assert results == [
        {
            "source": "web",
            "title": "Titre & exemple",
            "url": "https://example.com/page",
            "snippet": "Un extrait utile.",
        },
        {
            "source": "web",
            "title": "Deuxième",
            "url": "https://second.example/",
            "snippet": "",
        },
    ]


def test_web_search_appelle_duckduckgo(monkeypatch):
    calls = {}

    class FakeResponse:
        text = (
            '<a class="result__a" href="https://example.com/">Exemple</a>'
        )

        def raise_for_status(self):
            pass

    def fake_get(url, **kwargs):
        calls["url"] = url
        calls["kwargs"] = kwargs
        return FakeResponse()

    monkeypatch.setattr(search_agent_module.httpx, "get", fake_get)

    results = search_agent_module.web_search("qdrant", limit=3)

    assert calls["url"] == search_agent_module.WEB_SEARCH_ENDPOINT
    assert calls["kwargs"]["params"] == {"q": "qdrant"}
    assert results[0]["url"] == "https://example.com/"
