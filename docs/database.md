# Base de données

## PostgreSQL

Connexion : variable `DATABASE_URL` (voir `.env.example`).
Avec `docker compose up -d`, l'adresse est `postgresql://athena:athena@localhost:5433/athena`.

### Migrations

Elles vivent dans `services/api/migrations/` et sont rejouables sans risque.

```bash
cd services/api
python -m migrations.run
```

Le lanceur exécute chaque fichier `.sql` dans l'ordre alphabétique, en une transaction par fichier. Les fichiers ne doivent pas contenir `BEGIN` / `COMMIT`.

### Table `conversations`

| Colonne | Type | Détails |
| --- | --- | --- |
| `id` | `BIGSERIAL` | clé primaire |
| `message` | `TEXT` | message de l'utilisateur |
| `response` | `TEXT` | réponse d'ATHENA |
| `created_at` | `TIMESTAMPTZ` | défaut `NOW()` |

Index : `conversations_created_at_idx (created_at DESC)`.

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
