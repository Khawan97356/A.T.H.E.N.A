# ATHENA

**Autonomous Thinking Heuristic Enhanced Neural Assistant** — assistant intelligent personnel, exécuté en local.

Le dépôt contient deux applications :

| Dossier | Contenu | Technologie |
| --- | --- | --- |
| `apps/frontend/` | Interface web (Dashboard, Chat, Historique, Mémoire, Agents, Plans, Paramètres) | React 19, TypeScript, Vite, TailwindCSS 4 |
| `services/api/` | API : dialogue, mémoire, agents, santé | FastAPI, SQLAlchemy, PostgreSQL, Qdrant, Ollama |

## Fonctionnalités

- **Dialogue** : `POST /chat` (et `POST /chat/stream` en Server-Sent Events) combinent la mémoire structurée (PostgreSQL), les souvenirs sémantiques (Qdrant), l'historique récent et les outils locaux autorisés. Le client peut fournir `session_id` pour rattacher l'échange à une session.
- **Mémoire automatique & consolidation** : après chaque réponse, un petit modèle (`qwen3:4b`) extrait les faits durables du message et les enregistre en tâche de fond. `technologies` et `interests` acceptent plusieurs valeurs et sont fusionnées sans doublons avec les valeurs existantes (plafonnées à 200 caractères).
- **Mémoire manuelle** : lister, rechercher, ajouter, modifier et supprimer des souvenirs depuis l'interface ou l'API.
- **Historique & audit** : la page Historique affiche les sessions avec leur résumé de fin (`GET /sessions`), les échanges enregistrés (`GET /conversations`) et le journal d'actions filtrable par statut (`GET /actions/logs`). Le bouton « Terminer la session » du Chat enregistre un résumé de fin en base (`POST /sessions/{id}/end`).
- **Outils & actions validées** : `ToolManager` expose les outils `read`, `write` et `sensitive`. Par défaut, `SENSITIVE` est toujours bloqué et `WRITE` reste désactivé (`allow_write=False`). `ATHENA_ALLOW_WRITE=true` active les écritures uniquement si les contrôles de démarrage passent (journal d'audit et table des approbations opérationnels, politique de permission cohérente). Une écriture exécutée passe toujours par la chaîne d'approbation (`/actions/*`) : l'exécution directe est refusée et journalisée.
- **Contrôle du PC** : l'outil `run_command` (niveau écriture) exécute uniquement des commandes nommées de la liste blanche `ATHENA_ALLOWED_COMMANDS` (objet JSON nom logique → arguments, vide par défaut), sans shell, dans un dossier autorisé (`ATHENA_ALLOWED_DIRS`), avec un délai maximal (`ATHENA_COMMAND_TIMEOUT`, 10 s par défaut) et une sortie tronquée. Il exige l'activation des écritures et la chaîne d'approbation.
- **Agents** : `memory_agent`, `planner_agent`, `search_agent`, listables et exécutables par l'API et depuis la page Agents. `search_agent` cherche par mots-clés dans `docs/*.md` et `README.md` (dossier modifiable avec `ATHENA_DOCS_DIR`) et, si `ATHENA_WEB_SEARCH_ENABLED=true`, ajoute des résultats web DuckDuckGo (titre, adresse, extrait).
- **Panneau de plans** : la page Plans lance `/plan` (`POST /plan`) depuis l'interface, affiche les étapes proposées et permet de les enregistrer sans les régénérer (`POST /plans` avec `steps`).
- **Recherche sémantique** : la page Mémoire affiche les souvenirs Qdrant les plus proches d'une question (`GET /memories/semantic?q=...`), avec leur score de proximité.
- **Authentification locale optionnelle** : définir `ATHENA_API_TOKEN` active une vérification `Authorization: Bearer <token>` (en temps constant) sur toutes les routes API sauf `/` et `/health`.
- **Voix locale** : si `ATHENA_VOICE_ENABLED=true`, le Chat propose « Parler » (enregistrement du micro, transcription locale par `faster-whisper` via `POST /voice/transcribe`) et « Lire la réponse à voix haute » (synthèse locale `pyttsx3` via `POST /voice/speak`). État exposé par `GET /voice/status`. Dépendances optionnelles : `pip install -r services/api/requirements-voice.txt` (et `espeak-ng` sous Linux).
- **Santé** : `/health` vérifie la base, Ollama et Qdrant.

## Prérequis

- Python 3.12
- Node.js 22 et npm
- Docker (PostgreSQL 17 et Qdrant)
- [Ollama](https://ollama.com) avec les modèles :

```bash
ollama pull qwen3:8b
ollama pull qwen3:4b
ollama pull nomic-embed-text
```

## Démarrage

### 1. Services (PostgreSQL + Qdrant)

```bash
docker compose up -d
```

### 2. API

```bash
cd services/api
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp ../../.env.example ../../.env   # puis adapter si besoin

python -m app.migrations.run
python ../../create_qdrant_collection.py

uvicorn app.main:app --reload
```

L'API écoute sur `http://localhost:8000`. Documentation interactive : `http://localhost:8000/docs`.

### 3. Frontend

```bash
cd apps/frontend
npm install
npm run dev
```

L'interface écoute sur `http://localhost:5173`. Elle appelle `http://localhost:8000` par défaut ; la variable `VITE_API_URL` permet de changer l'adresse.

## Endpoints

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/` | Message de vie |
| GET | `/health` | État de la base, d'Ollama et de Qdrant |
| POST | `/chat` | Question → réponse ; extraction mémoire en arrière-plan |
| POST | `/chat/stream` | Réponse en streaming SSE (`tool`, `delta`, `done`) |
| GET | `/memories?limit=30` | Liste des souvenirs |
| GET | `/memories/search?q=...` | Recherche dans les clés et les valeurs |
| GET | `/memories/semantic?q=...&limit=5` | Souvenirs Qdrant les plus proches d'une question, avec score |
| POST | `/memories` | Ajouter un souvenir `{key, value}` |
| PUT | `/memories/{key}` | Modifier un souvenir `{value}` |
| DELETE | `/memories/{key}` | Supprimer un souvenir |
| GET | `/conversations?limit=20` | Historique des échanges |
| GET | `/sessions?limit=20` | Sessions de conversation avec leur résumé de fin |
| GET | `/sessions/{id}` | Session, résumé et échanges |
| POST | `/sessions/{id}/end` | Terminer une session et enregistrer son résumé |
| GET | `/agents` | Liste des agents |
| POST | `/agents/{name}/run` | Exécuter un agent `{input}` |
| POST | `/plan` | Demander un plan à `planner_agent` `{goal}` |
| GET / POST | `/plans` | Lister, ou créer et enregistrer un plan (`steps` fournies = enregistrement direct sans Qwen) |
| GET / DELETE | `/plans/{id}` | Lire ou supprimer un plan |
| PATCH | `/plans/{id}/steps/{step_id}` | Cocher/décocher une étape |
| GET | `/tools` | Liste et schémas des outils enregistrés |
| GET | `/tools/config` | Dossiers/apps autorisés et politique active (`allow_write`, `write_activation`, `sensitive_enabled`, `auth_enabled`) |
| POST | `/tools/{name}/execute` | Exécuter un outil (soumis à `ToolManager`) |
| GET | `/actions/pending` | Lister les demandes d'actions en attente |
| POST | `/actions/request` | Proposer une action pour validation |
| POST | `/actions/{id}/approve` | Valider et tenter l'exécution d'une action |
| POST | `/actions/{id}/reject` | Refuser une action en attente |
| GET | `/actions/logs` | Journal d'audit des outils et actions (filtrable par `tool_name` / `status`) |
| GET | `/voice/status` | État de la voix locale (activée, reconnaissance et synthèse disponibles) |
| POST | `/voice/transcribe` | Transcrit un fichier audio envoyé (`multipart` champ `file`) en texte local |
| POST | `/voice/speak` | Lit un texte `{text}` avec la synthèse locale et renvoie un WAV |

## Variables d'environnement

Voir [`.env.example`](.env.example) :

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `DATABASE_URL` | — | Connexion PostgreSQL (obligatoire) |
| `OLLAMA_HOST` | `http://localhost:11434` | Serveur Ollama |
| `ATHENA_CHAT_MODEL` | `qwen3:8b` | Modèle de dialogue |
| `ATHENA_EXTRACTION_MODEL` | `qwen3:4b` | Modèle d'extraction mémoire |
| `ATHENA_EXTRACTION_TIMEOUT` | `30` | Délai max de l'extraction (secondes) |
| `ATHENA_HISTORY_LIMIT` | `10` | Nombre de tours envoyés au modèle |
| `ATHENA_MEMORY_LIMIT` | `30` | Souvenirs lus par requête |
| `QDRANT_HOST` / `QDRANT_PORT` | `localhost` / `6333` | Serveur Qdrant |
| `ATHENA_EMBED_MODEL` | `nomic-embed-text` | Modèle d'embeddings |
| `ATHENA_DOCS_DIR` | `docs/` du dépôt | Dossier lu par `search_agent` |
| `ATHENA_WEB_SEARCH_ENABLED` | `false` | Active la recherche web DuckDuckGo dans `search_agent` |
| `ATHENA_WEB_SEARCH_TIMEOUT` | `10` | Délai maximal de la requête web (secondes) |
| `ATHENA_ALLOWED_DIRS` | `docs/` et `workspace/` | Dossiers autorisés pour les outils fichiers |
| `ATHENA_MAX_DOCUMENT_BYTES` | `200000` | Taille maximale d'un document lu/écrit |
| `ATHENA_ALLOWED_APPS` | Liste intégrée | Liste blanche JSON des applications pour `open_app` |
| `ATHENA_ALLOWED_COMMANDS` | vide | Liste blanche JSON des commandes pour `run_command` (aucune par défaut) |
| `ATHENA_COMMAND_TIMEOUT` | `10` | Délai maximal d'une commande autorisée (1 à 60 secondes) |
| `ATHENA_API_TOKEN` | — (désactivé) | Jeton Bearer optionnel protégeant l'API (sauf `/` et `/health`) |
| `ATHENA_ALLOW_WRITE` | `false` | Demande l'activation des outils d'écriture ; effective seulement si les contrôles d'audit et d'approbation passent au démarrage |
| `ATHENA_VOICE_ENABLED` | `false` | Active l'interaction vocale locale (endpoints `/voice/*` et boutons du Chat) |
| `ATHENA_WHISPER_MODEL` | `base` | Modèle `faster-whisper` pour la reconnaissance vocale |
| `ATHENA_VOICE_LANGUAGE` | `fr` | Langue de reconnaissance vocale |
| `ATHENA_VOICE_RATE` | `170` | Vitesse de synthèse vocale (80 à 300 mots/minute) |
| `ATHENA_VOICE_NAME` | — | Voix système à utiliser pour la synthèse (optionnel) |

## Tests

```bash
cd services/api
pytest -q --ignore=tests/integration    # tests unitaires, sans base ni Ollama
pytest -q tests/integration             # nécessite PostgreSQL, Qdrant et Ollama
```

Les tests d'intégration utilisent la base `DATABASE_URL` et écrivent dedans. Sans Ollama installé, `python scripts/fake_ollama.py` démarre un faux serveur local adapté à ces tests. La CI lance un job d'intégration avec PostgreSQL, Qdrant et ce faux serveur.

## Structure

```
apps/frontend/          Interface React
docs/                   Cahier des charges, architecture, base de données, feuille de route
services/api/
  app/
    database/           Connexion SQLAlchemy
    migrations/         SQL (001–007) + lanceur `python -m app.migrations.run`
    repositories/       Accès PostgreSQL (plans, actions, approbations)
    security/           Identité et authentification Bearer optionnelle
    services/           Brain, mémoire, contexte, agents, outils, voix, santé, Qdrant
    main.py             Point d'entrée uvicorn
  scripts/              Faux serveur Ollama pour les tests d'intégration
  tests/                Tests unitaires et d'intégration
.github/workflows/ci.yml  Intégration continue
```

## Limites connues

- L'extraction mémoire tourne après l'envoi de la réponse : un souvenir est utilisable au message suivant.
- La recherche web de `search_agent` est désactivée par défaut ; une fois activée, elle dépend de la disponibilité de DuckDuckGo.
- L'authentification locale (`ATHENA_API_TOKEN`) est optionnelle et mono-utilisateur ; aucun système multi-comptes n'est branché sur `athena_users` pour l'instant.
- Les actions `SENSITIVE` restent toujours désactivées et `WRITE` est désactivé par défaut (`allow_write=False`). Quand `ATHENA_ALLOW_WRITE=true` l'active, seules les actions passées par la chaîne d'approbation s'exécutent.
- La voix locale est optionnelle : il faut installer `requirements-voice.txt`, `espeak-ng` sous Linux, télécharger un modèle Whisper et l'activer avec `ATHENA_VOICE_ENABLED=true`.
- La vision décrite dans le cahier des charges n'est pas encore implémentée. Le contrôle du PC reste limité à la liste blanche de `run_command`.
