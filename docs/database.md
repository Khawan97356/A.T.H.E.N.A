# Base de données

## PostgreSQL

Connexion : variable `DATABASE_URL` (voir `.env.example`).
Avec `docker compose up -d`, l'adresse est `postgresql://athena:athena@localhost:5433/athena`.

### Migrations

Elles vivent dans `services/api/app/migrations/` et sont rejouables sans risque.

```bash
cd services/api
python -m app.migrations.run
```

Le lanceur exécute chaque fichier `.sql` dans l'ordre alphabétique (`001` à `007`), en une transaction par fichier. Les fichiers ne doivent pas contenir `BEGIN` / `COMMIT`.

### Table `conversations`

| Colonne | Type | Détails |
| --- | --- | --- |
| `id` | `BIGSERIAL` | clé primaire |
| `message` | `TEXT` | message de l'utilisateur |
| `response` | `TEXT` | réponse d'ATHENA |
| `created_at` | `TIMESTAMPTZ` | défaut `NOW()` |
| `session_id` | `BIGINT` | FK `conversation_sessions(id)` (`ON DELETE SET NULL`), `NULL` pour les anciens échanges |

Index : `conversations_created_at_idx (created_at DESC)`, `conversations_session_id_idx (session_id)`.

### Table `conversation_sessions` (`007_conversation_sessions.sql`)

Une session regroupe les échanges d'une conversation et garde le résumé de fin.

| Colonne | Type | Détails |
| --- | --- | --- |
| `id` | `BIGSERIAL` | clé primaire |
| `session_key` | `TEXT` | clé fournie par le client (Chat), **unique** |
| `title` | `TEXT` | début du premier message (80 caractères max) |
| `summary` | `TEXT` | résumé de fin de session, vide tant que la session n'est pas terminée |
| `message_count` | `INTEGER` | nombre d'échanges rattachés |
| `started_at` | `TIMESTAMPTZ` | début de la session |
| `updated_at` | `TIMESTAMPTZ` | dernier échange ou fin de session |
| `ended_at` | `TIMESTAMPTZ` | date de fin (`NULL` si la session est en cours) |

Index : `conversation_sessions_key_key (session_key)` unique, `conversation_sessions_updated_at_idx (updated_at DESC)`.

### Table `memories`

| Colonne | Type | Détails |
| --- | --- | --- |
| `id` | `BIGSERIAL` | clé primaire |
| `memory_key` | `TEXT` | clé du souvenir, **unique** |
| `memory_value` | `TEXT` | valeur du souvenir |
| `created_at` | `TIMESTAMPTZ` | défaut `NOW()` |
| `updated_at` | `TIMESTAMPTZ` | mise à jour à chaque écriture |

Index :
- `memories_memory_key_key (memory_key)` — unique, requis par `ON CONFLICT (memory_key)` dans `save_memories()` ;
- `memories_updated_at_idx (updated_at DESC)`.

Clés produites par l'extraction automatique : `user_name`, `project_name`, `location`, `preferred_language`, `job`, `technologies`, `interests`. `technologies` et `interests` peuvent venir d'une liste JSON ; elles sont stockées en texte, valeurs séparées par `, ` (exemple : `React, Python`). L'API manuelle (`POST /memories`) accepte toute clé en minuscules : `^[a-z][a-z0-9_]{0,63}$`.

### Tables `plans` et `plan_steps` (`002_plans.sql`)

- `plans` : `id`, `goal`, `status` (`active`, `completed`, `cancelled`), `created_at`, `updated_at`.
- `plan_steps` : `id`, `plan_id` (FK `plans.id` `ON DELETE CASCADE`), `position` (unique par plan, > 0), `description`, `completed`, `created_at`.

### Table canonique `tool_approvals` et `action_logs` (`003`–`006`)

- `tool_approvals` (unifiée par `006_unify_approvals.sql`) : source unique de vérité pour l'API (`/actions/*`) et `ApprovalService`. Colonnes : `id`, `tool_name`, `permission`, `arguments` JSONB, `reason`, `source`, `status` (`pending`, `approved`, `rejected`, `executing`, `executed`, `failed`, `expired`), `result`, `error`, `created_at`, `expires_at` (défaut 5 min), `decided_at`, `executed_at`, `requested_by`, `decided_by`.
- `action_logs` : journal d'audit des exécutions, refus et échecs (`tool_name`, `permission`, `arguments`, `approved`, `status`, `source`, `approval_id` FK vers `tool_approvals(id) ON DELETE SET NULL`, `pending_action_id` conservé pour compatibilité ascendante, `result`, `error`, `created_at`).
- `pending_actions` : table historique conservée de façon non destructive par `006_unify_approvals.sql`, mais plus écrite par l'API.
- `athena_users` : table préparatoire pour l'identité utilisateur (`id` UUID, `username` unique, `created_at`).

### Requêtes utiles

```sql
-- Tous les souvenirs, du plus récent au plus ancien
SELECT memory_key, memory_value, updated_at FROM memories ORDER BY updated_at DESC;

-- Recherche
SELECT memory_key, memory_value FROM memories
WHERE memory_value ILIKE '%kourou%';

-- Nettoyer des doublons avant de créer l'index unique
DELETE FROM memories a USING memories b
WHERE a.id > b.id AND a.memory_key = b.memory_key;
```

## Qdrant

- Collection : `athena_memories`
- Taille des vecteurs : `768` (modèle `nomic-embed-text`)
- Distance : `COSINE`
- Payload : `{ "text": "<échange ou phrase>" }`

Création (une fois, Qdrant démarré) :

```bash
python create_qdrant_collection.py
```

Qdrant est optionnel pour le dialogue : si la recherche sémantique échoue, `ask_athena()` répond quand même avec la mémoire structurée et l'historique.
