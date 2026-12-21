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
| `security/identity.py` | Dataclass `AuthenticatedUser` et garde `require_authenticated_user()` |
| `security/auth.py` | Authentification Bearer optionnelle via `ATHENA_API_TOKEN` (`secrets.compare_digest`), appliquée à toutes les routes sauf `/` et `/health` |
| `services/main.py` | Routes FastAPI (`/chat`, `/chat/stream`, `/memories` (dont `/memories/semantic`), `/conversations`, `/sessions`, `/agents`, `/plan`, `/plans`, `/tools`, `/actions`, `/voice`, `/health`), modèles Pydantic, CORS |
| `services/brain.py` | `ask_athena()`, `ask_athena_stream()` (SSE) et `remember()` (extraction) |
| `services/context.py` | `build_user_context()` : souvenirs structurés injectés dans le prompt |
| `services/memory.py` | Requêtes SQL sur `conversations` et `memories`, consolidation des listes `technologies` / `interests` |
| `services/sessions.py` | Sessions de conversation : création/mise à jour à chaque échange (`touch_session`), liste et détail, résumé déterministe de fin de session (`end_session`, `build_session_summary`) |
| `services/extraction/memory_extractor.py` | Appel Ollama avec schéma JSON strict, validation Pydantic, liste blanche `MEMORY_KEYS` |
| `services/vector_store.py` | Embeddings `nomic-embed-text`, écriture et recherche Qdrant (`search_memories`, `search_memories_scored` avec score, `get_semantic_context`) |
| `services/health.py` | `check_database()`, `check_ollama()`, `check_qdrant()` |
| `services/voice.py` | Voix locale : `get_voice_status()`, `transcribe_audio()` (`faster-whisper`), `synthesize_speech()` (`pyttsx3`), activée par `ATHENA_VOICE_ENABLED=true` |
| `services/agents/base.py` | Contrat `BaseAgent` : `name`, `description`, `execute()`, `describe()` |
| `services/agents/agent_manager.py` | Registre des agents : `list_agents()`, `get()`, `make_plan()`, `gather_context()` |
| `services/agents/*_agent.py` | `memory_agent` (mémoire filtrée), `planner_agent` (plan via Qwen), `search_agent` (recherche dans `docs/*.md` et `README.md`, plus DuckDuckGo si `ATHENA_WEB_SEARCH_ENABLED=true`) |
| `services/tools/base.py` | Contrat `BaseTool`, `PermissionLevel` (`read`, `write`, `sensitive`), `describe()`, `to_ollama_schema()` |
| `services/tools/permissions.py` | `PermissionManager` : autorise `read`, exige `approved=True` pour `write`/`sensitive` |
| `services/tools/manager.py` | `ToolManager` : enregistrement, métadonnées, schémas Ollama, audit (`audit_logger`), blocage `SENSITIVE` et `WRITE` (sauf `allow_write=True`), et pour `WRITE` : audit obligatoire et exécution uniquement via la chaîne d'approbation (`source` = `approved_action` / `approval_service` + `pending_action_id`) |
| `services/tools/registry.py` | Registre global des outils autorisés (`audit_logger=log_action`) puis `configure_write_access(tool_manager)` |
| `services/tools/write_activation.py` | Activation contrôlée de `allow_write` : `ATHENA_ALLOW_WRITE=true` + contrôles (audit configuré et sondé, `tool_approvals` sondé, politique de permission) ; statut dans `GET /tools/config` (`write_activation`) |
| `services/tools/approval_service.py` | Service d'approbation atomique lié à `tool_approvals` (couche préparatoire avec vérification d'acteur) |
| `services/tools/security.py` | Listes blanches des dossiers, extensions, applications et commandes autorisés (`get_allowed_commands`, `get_command_timeout`) |
| `services/tools/*.py` | Outils `read` (`system_info`, `current_datetime`, `search_memories`, `search_docs`, `search_files`, `read_document`), `write` (`create_folder`, `create_file`, `organize_files`, `run_command`) et `sensitive` (`open_app`) |
| `repositories/plans.py` | Persistance PostgreSQL des plans et calcul automatique du statut (`active` / `completed`) |
| `repositories/actions.py` | Adaptateur unifié déléguant les demandes à `approvals.py` (`tool_approvals`) + journal `action_logs` |
| `repositories/approvals.py` | Repository canonique atomique de `tool_approvals` (expiration, identité, résultat/erreur) |

## Déroulement d'un message (`POST /chat`)

1. `ask_athena(message)` lit les souvenirs structurés (`build_user_context()`).
2. Il cherche les souvenirs proches dans Qdrant (`get_semantic_context()`), avec `limit=5`. Si Qdrant échoue, le dialogue continue sans.
3. Il ajoute l'historique (`get_recent_conversations(limit=ATHENA_HISTORY_LIMIT)`), puis le message.
4. Il appelle `ollama.chat` avec `ATHENA_CHAT_MODEL` et les schémas d'outils `READ` générés par `tool_manager.get_ollama_schemas()`.
5. Si le modèle demande des `tool_calls` (plafonnés à `MAX_TOOL_CALLS = 5`), seuls les outils `READ` enregistrés sont exécutés avec `approved=False`, puis leurs résultats JSON sont renvoyés au modèle pour générer la réponse finale.
6. Il enregistre l'échange dans `conversations` (rattaché à sa session si `session_id` est fourni) et le texte dans Qdrant (échec toléré).
7. La réponse part au client. Ensuite, `BackgroundTasks` lance `remember(message)` : `extract_memories_with_llm()` puis `save_memories()` (upsert sur `memory_key`).

## Sessions de conversation

- Le Chat génère un identifiant de session (`crypto.randomUUID()`) et l'envoie avec chaque message (`session_id`).
- À chaque échange, `save_conversation()` met à jour la ligne `conversation_sessions` (titre = premier message, compteur, `updated_at`) et rattache l'échange via `conversations.session_id`.
- « Terminer la session » appelle `POST /sessions/{id}/end` : `end_session()` calcule un résumé déterministe (nombre d'échanges, début, dernière question, dernière réponse), le stocke dans `summary` et fixe `ended_at` (idempotent).
- Un nouveau message dans une session terminée la rouvre et efface son résumé.
- La page Historique liste les sessions (`GET /sessions`) et leur résumé.

Conséquence : un fait appris n'est disponible qu'au message suivant.

## Voix locale

- `ATHENA_VOICE_ENABLED=true` active le bloc vocal du Chat et les routes `GET /voice/status`, `POST /voice/transcribe` (fichier audio, 10 Mo max) et `POST /voice/speak` (texte, 2000 caractères max, réponse `audio/wav`).
- Reconnaissance : `faster-whisper` sur CPU (`int8`), modèle chargé une seule fois (`ATHENA_WHISPER_MODEL`, `base` par défaut), langue `ATHENA_VOICE_LANGUAGE` (`fr`).
- Synthèse : `pyttsx3` (voix système ; `espeak-ng` sous Linux), vitesse `ATHENA_VOICE_RATE`.
- Ces moteurs sont optionnels (`requirements-voice.txt`) : s'ils manquent, `/voice/status` l'indique et les routes répondent `503` avec un message clair.

## Panneau de plans

- La page Plans envoie l'objectif à `POST /plan` : `planner_agent` génère les étapes sans les enregistrer.
- Le panneau affiche les étapes numérotées. Le bouton « Enregistrer ce plan » appelle `POST /plans` avec `{goal, steps}` : les étapes fournies sont validées (non vides, 500 caractères max, 1 à 10 étapes) puis enregistrées sans rappeler Qwen.
- Sans `steps`, `POST /plans` conserve l'ancien comportement (génération Qwen puis enregistrement).

## Recherche sémantique dans l'interface

- La page Mémoire contient un bloc « Recherche sémantique (Qdrant) » : l'utilisateur pose une question, le front appelle `GET /memories/semantic?q=...&limit=5`.
- L'API calcule l'embedding (`nomic-embed-text`), interroge Qdrant (`search_memories_scored`) et renvoie `{"memories": [{"text", "score"}]}`.
- Si Qdrant ou Ollama échoue, l'API répond `503` avec un message clair ; le reste de la page Mémoire continue de fonctionner.

## Extraction mémoire

- Le modèle reçoit `MEMORY_SCHEMA` (objet JSON, clés imposées, `additionalProperties: false`).
- Les clés autorisées : `user_name`, `project_name`, `location`, `preferred_language`, `job`, `technologies`, `interests`.
- Pydantic refuse les valeurs vides, trop courtes (< 2) ou trop longues (> 200).
- `technologies` et `interests` acceptent une liste JSON ou une chaîne. Une liste est nettoyée (doublons et valeurs invalides retirés) puis jointe par `, ` avant l'écriture en base.
- Toute erreur (Ollama éteint, JSON invalide, base indisponible) est journalisée et n'interrompt jamais le dialogue.

## Frontend (`apps/frontend/`)

| Fichier | Rôle |
| --- | --- |
| `src/app/router.tsx` | Routes : `/`, `/chat`, `/history`, `/memory`, `/agents`, `/plans`, `/tools`, `/settings` |
| `src/layouts/MainLayout.tsx` | Barre latérale et zone de contenu |
| `src/services/api.ts` | Client HTTP centralisé (`apiFetch`, jeton Bearer), streaming SSE `/chat/stream`, agents, santé, mémoire |
| `src/services/plans.ts` | Appels `/plans` (plans persistés, enregistrement direct d'étapes déjà générées) |
| `src/services/tools.ts` | Appels `/tools`, `/tools/config`, `/tools/{name}/execute`, `/actions/*` |
| `src/pages/Dashboard.tsx` | Affiche l'état réel des services via `/health` |
| `src/pages/Chat.tsx` | Envoi d'un message en streaming SSE, affichage des outils sollicités, session en cours et bouton « Terminer la session » (résumé enregistré), dictée micro et lecture vocale de la réponse si la voix est activée |
| `src/pages/History.tsx` | Sessions avec leur résumé (`/sessions`), historique des échanges (`/conversations`) et journal d'actions filtrable (`/actions/logs`) |
| `src/pages/Memory.tsx` | Liste, recherche par mots-clés, recherche sémantique Qdrant (avec score), ajout, modification, suppression des souvenirs |
| `src/pages/Agents.tsx` | Liste réelle des agents (`/agents`), exécution directe (`/agents/{name}/run`) et gestion des plans persistés |
| `src/pages/Plans.tsx` | Panneau de plans : lance `/plan`, affiche les étapes et permet de les enregistrer |
| `src/pages/Tools.tsx` | Outils enregistrés, politique serveur active (`allow_write`, `sensitive_enabled`, `auth_enabled`), validation des actions en attente |
| `src/pages/Settings.tsx` | Adresse de l'API, configuration du jeton Bearer local (`ATHENA_API_TOKEN`) et test de connexion |

## Variables d'environnement

Voir `.env.example` à la racine. `services/api` charge le fichier avec `python-dotenv`.

## Limites d'architecture actuelles

- Authentification optionnelle par jeton partagé (`ATHENA_API_TOKEN`) : pas encore de comptes utilisateurs complets ni de rôles branchés sur `athena_users`.
- Les actions `SENSITIVE` restent toujours désactivées et `WRITE` est désactivé par défaut (`allow_write=False`). L'activation par `ATHENA_ALLOW_WRITE=true` exige des contrôles de démarrage réussis ; une écriture ne s'exécute que via la chaîne d'approbation.
- Le contrôle du PC passe par l'outil `run_command` : liste blanche de commandes (`ATHENA_ALLOWED_COMMANDS`, vide par défaut), dossier de travail dans `ATHENA_ALLOWED_DIRS`, sans shell, délai borné (`ATHENA_COMMAND_TIMEOUT`), sortie tronquée (20 000 caractères) et chaîne d'approbation obligatoire (niveau écriture).
- `search_agent` interroge DuckDuckGo (sans clé API) seulement si `ATHENA_WEB_SEARCH_ENABLED=true` ; une panne réseau est tolérée et les résultats locaux restent renvoyés.
- La voix locale dépend de paquets optionnels et d'un modèle Whisper téléchargé ; la vision n'est pas encore implémentée.
- Les tests d'intégration écrivent dans la vraie base ; la CI les lance avec PostgreSQL, Qdrant et un faux serveur Ollama (`services/api/scripts/fake_ollama.py`).
