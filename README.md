# ATHENA

**Autonomous Thinking Heuristic Enhanced Neural Assistant** — assistant intelligent personnel, exécuté en local.

Le dépôt contient deux applications :

| Dossier | Contenu | Technologie |
| --- | --- | --- |
| `apps/frontend/` | Interface web (Dashboard, Chat, Historique, Mémoire, Agents, Paramètres) | React 19, TypeScript, Vite, TailwindCSS 4 |
| `services/api/` | API : dialogue, mémoire, agents, santé | FastAPI, SQLAlchemy, PostgreSQL, Qdrant, Ollama |

## Fonctionnalités

- **Dialogue** : `POST /chat` combine la mémoire structurée (PostgreSQL), les souvenirs sémantiques (Qdrant) et l'historique récent.
- **Mémoire automatique** : après chaque réponse, un petit modèle (`qwen3:4b`) extrait les faits durables du message et les enregistre en tâche de fond. `technologies` et `interests` acceptent plusieurs valeurs (liste JSON, stockée séparée par des virgules).
- **Mémoire manuelle** : lister, rechercher, ajouter, modifier et supprimer des souvenirs depuis l'interface ou l'API.
- **Historique** : la page Historique affiche les échanges enregistrés (`GET /conversations`).
- **Agents** : `memory_agent`, `planner_agent`, `search_agent`, listables et exécutables par l'API. `search_agent` cherche par mots-clés dans `docs/*.md` et `README.md` (dossier modifiable avec `ATHENA_DOCS_DIR`).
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

python -m migrations.run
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
| GET | `/memories?limit=30` | Liste des souvenirs |
| GET | `/memories/search?q=...` | Recherche dans les clés et les valeurs |
| POST | `/memories` | Ajouter un souvenir `{key, value}` |
| PUT | `/memories/{key}` | Modifier un souvenir `{value}` |
| DELETE | `/memories/{key}` | Supprimer un souvenir |
| GET | `/conversations?limit=20` | Historique des échanges |
| GET | `/agents` | Liste des agents |
| POST | `/agents/{name}/run` | Exécuter un agent `{input}` |
| POST | `/plan` | Demander un plan à `planner_agent` `{goal}` |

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
    services/           Brain, mémoire, contexte, agents, santé, Qdrant
    main.py             Point d'entrée uvicorn
  migrations/           SQL + lanceur `python -m migrations.run`
  scripts/              Faux serveur Ollama pour les tests d'intégration
  tests/                Tests unitaires et d'intégration
.github/workflows/ci.yml  Intégration continue
```

## Limites connues

- L'extraction mémoire tourne après l'envoi de la réponse : un souvenir est utilisable au message suivant.
- `search_agent` ne cherche que dans la documentation locale, pas sur le web.
- Aucune authentification : l'API est prévue pour un usage local.
- La voix, la vision et le contrôle du PC décrits dans le cahier des charges ne sont pas encore implémentés.
