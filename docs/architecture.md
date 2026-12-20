# Architecture d'ATHENA

## Vue d'ensemble

```
┌──────────────────────┐        HTTP (JSON)        ┌───────────────────────────┐
│  apps/frontend       │  ─────────────────────▶   │  services/api (FastAPI)   │
│  React 19 + Vite     │  http://localhost:8000    │  app/main.py → app/services/main.py
└──────────────────────┘                           └───────┬─────────┬─────────┘
                                                           │         │
                          ┌────────────────────────────────┘         └─────────────────────┐
                          ▼                                                            ▼
              ┌────────────────────────┐                                   ┌──────────────────────────┐
              │  PostgreSQL 17         │                                   │  Ollama (localhost)      │
              │  tables :              │                                   │  qwen3:8b  (dialogue)    │
              │   - conversations      │                                   │  qwen3:4b  (extraction)  │
              │   - memories           │                                   │  nomic-embed-text        │
              └────────────────────────┘                                   └────────────┬─────────────┘
                                                                                       │ vecteurs
                                                                                       ▼
                                                                          ┌──────────────────────────┐
                                                                          │  Qdrant                  │
                                                                          │  collection athena_memories │
                                                                          └──────────────────────────┘
```

## Modules de l'API (`services/api/app/`)

| Fichier | Responsabilité |
| --- | --- |
| `main.py` | Point d'entrée uvicorn : réexporte `app` depuis `services/main.py` |
| `database/connection.py` | Moteur SQLAlchemy créé depuis `DATABASE_URL` |
| `services/main.py` | Routes FastAPI, modèles Pydantic, CORS, `AgentManager` |
| `services/brain.py` | `ask_athena()` (dialogue) et `remember()` (extraction) |
| `services/context.py` | `build_user_context()` : souvenirs structurés injectés dans le prompt |
| `services/memory.py` | Toutes les requêtes SQL sur `conversations` et `memories` |
| `services/extraction/memory_extractor.py` | Appel Ollama avec schéma JSON strict, validation Pydantic, liste blanche `MEMORY_KEYS` |
| `services/vector_store.py` | Embeddings `nomic-embed-text`, écriture et recherche Qdrant |
| `services/health.py` | `check_database()`, `check_ollama()`, `check_qdrant()` |
| `services/agents/base.py` | Contrat `BaseAgent` : `name`, `description`, `execute()`, `describe()` |
| `services/agents/agent_manager.py` | Registre des agents : `list_agents()`, `get()`, `make_plan()`, `gather_context()` |
| `services/agents/*_agent.py` | `memory_agent` (mémoire filtrée), `planner_agent` (plan via Qwen), `search_agent` (recherche dans `docs/*.md` et `README.md`) |
| `services/tools/base.py` | Contrat `BaseTool`, `PermissionLevel` (`read`, `write`, `sensitive`), `describe()`, `to_ollama_schema()` |
| `services/tools/permissions.py` | `PermissionManager` : autorise `read`, exige `approved=True` pour `write`/`sensitive` |
| `services/tools/manager.py` | `ToolManager` : enregistrement, métadonnées, schémas Ollama filtrés par permission, exécution journalisée |
| `services/tools/registry.py` | Registre global des outils autorisés |
| `services/tools/*.py` | Outils en lecture : `system_info`, `current_datetime`, `search_memories`, `search_docs` |
| `repositories/plans.py` | Persistance PostgreSQL des plans et calcul automatique du statut (`active` / `completed`) |

## Déroulement d'un message (`POST /chat`)

1. `ask_athena(message)` lit les souvenirs structurés (`build_user_context()`).
2. Il cherche les souvenirs proches dans Qdrant (`get_semantic_context()`), avec `limit=5`. Si Qdrant échoue, le dialogue continue sans.
3. Il ajoute l'historique (`get_recent_conversations(limit=ATHENA_HISTORY_LIMIT)`), puis le message.
4. Il appelle `ollama.chat` avec `ATHENA_CHAT_MODEL` et les schémas d'outils `READ` générés par `tool_manager.get_ollama_schemas()`.
5. Si le modèle demande des `tool_calls` (plafonnés à `MAX_TOOL_CALLS = 5`), seuls les outils `READ` enregistrés sont exécutés avec `approved=False`, puis leurs résultats JSON sont renvoyés au modèle pour générer la réponse finale.
6. Il enregistre l'échange dans `conversations` et le texte dans Qdrant (échec toléré).
7. La réponse part au client. Ensuite, `BackgroundTasks` lance `remember(message)` : `extract_memories_with_llm()` puis `save_memories()` (upsert sur `memory_key`).

Conséquence : un fait appris n'est disponible qu'au message suivant.

## Extraction mémoire

- Le modèle reçoit `MEMORY_SCHEMA` (objet JSON, clés imposées, `additionalProperties: false`).
- Les clés autorisées : `user_name`, `project_name`, `location`, `preferred_language`, `job`, `technologies`, `interests`.
- Pydantic refuse les valeurs vides, trop courtes (< 2) ou trop longues (> 200).
- `technologies` et `interests` acceptent une liste JSON ou une chaîne. Une liste est nettoyée (doublons et valeurs invalides retirés) puis jointe par `, ` avant l'écriture en base.
- Toute erreur (Ollama éteint, JSON invalide, base indisponible) est journalisée et n'interrompt jamais le dialogue.

## Frontend (`apps/frontend/`)

| Fichier | Rôle |
| --- | --- |
| `src/app/router.tsx` | Routes : `/`, `/chat`, `/history`, `/memory`, `/agents`, `/tools`, `/settings` |
| `src/layouts/MainLayout.tsx` | Barre latérale et zone de contenu |
| `src/services/api.ts` | Appels `fetch` vers l'API (`VITE_API_URL`) |
| `src/services/plans.ts` | Appels `/plans` (plans persistés) |
| `src/services/tools.ts` | Appels `/tools` et `/tools/{name}/execute` |
| `src/pages/Dashboard.tsx` | Affiche l'état réel des services via `/health` |
| `src/pages/Chat.tsx` | Envoi d'un message et affichage de la réponse |
| `src/pages/History.tsx` | Historique des échanges lus via `/conversations` |
| `src/pages/Memory.tsx` | Liste, recherche, ajout, modification, suppression des souvenirs |
| `src/pages/Agents.tsx` | Liste des agents et gestion des plans persistés |
| `src/pages/Tools.tsx` | Liste des outils enregistrés, niveau de permission et exécution |
| `src/pages/Settings.tsx` | Adresse de l'API et test de connexion |

## Variables d'environnement

Voir `.env.example` à la racine. `services/api` charge le fichier avec `python-dotenv`.

## Limites d'architecture actuelles

- Pas d'authentification ni de rôles.
- Pas de serveur d'agents orchestré : `memory_agent` et `planner_agent` sont appelés à la demande.
- `search_agent` cherche seulement dans la documentation locale (pas de recherche web).
- Les tests d'intégration écrivent dans la vraie base ; la CI les lance avec PostgreSQL, Qdrant et un faux serveur Ollama (`services/api/scripts/fake_ollama.py`).
