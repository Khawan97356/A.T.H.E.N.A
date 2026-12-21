# Feuille de route d'ATHENA

État au 21 décembre 2026, basé sur le code présent dans le dépôt.

## Fait

- API FastAPI : `/chat`, `/memories` (liste, recherche, ajout, modification, suppression), `/conversations`, `/agents`, `/agents/{name}/run`, `/plan`, `/plans` (CRUD et suivi des étapes), `/tools`, `/tools/system`, `/tools/{name}/execute`, `/health`.
- Mémoire PostgreSQL : extractions automatiques en tâche de fond (schéma JSON strict + liste blanche de clés), historique des conversations, plans persistés avec mise à jour automatique du statut (`active` / `completed`).
- Mémoire sémantique Qdrant : embeddings `nomic-embed-text`, recherche des 5 souvenirs les plus proches.
- Agents : contrat `BaseAgent`, registre `AgentManager`, trois agents (`memory_agent`, `planner_agent` avec Qwen en local, `search_agent`).
- Système d'outils avec permissions (`read`, `write`, `sensitive`) : `ToolManager`, `PermissionManager`, schémas Ollama générés dynamiquement pour les outils en lecture seule (`system_info`, `current_datetime`, `search_memories`, `search_docs`), intégration dans `/chat` avec plafond d'appels.
- `search_agent` : recherche par mots-clés dans `docs/*.md` et `README.md`, résultats classés par pertinence avec extrait.
- Extraction mémoire : `technologies` et `interests` acceptent une liste JSON (stockée en texte séparé par des virgules).
- Interface React : Dashboard avec état réel des services, Chat, Historique (`/conversations`), Mémoire (ajout et recherche inclus), Agents (avec gestion et suivi des plans), Outils (`/tools`), Paramètres.
- Authentification locale optionnelle : jeton Bearer `ATHENA_API_TOKEN` (vérification en temps constant) protégeant les routes API sauf `/` et `/health`, configurable côté front dans Paramètres.
- Streaming des réponses : endpoint `POST /chat/stream` (SSE) consommé par la page Chat avec affichage des outils sollicités.
- Consolidation mémoire : fusion sans doublons des clés de type liste (`technologies`, `interests`) dans `save_memories()`.
- Exécution directe d'agents dans la page Agents (`GET /agents` + `POST /agents/{name}/run`).
- Journal d'audit filtrable dans la page Historique (`GET /actions/logs`) et affichage de la politique serveur active dans la page Outils (`GET /tools/config`).
- Unification des approbations : `tool_approvals` (`006_unify_approvals.sql`) sert désormais de table unique pour `/actions/*` et `ApprovalService`, avec expiration, transition atomique `pending → executing` et traçabilité `requested_by` / `decided_by`.
- Activation contrôlée des écritures : `allow_write` ne s'active que si `ATHENA_ALLOW_WRITE=true` et si les contrôles de démarrage réussissent (`write_activation.py`) : journal d'audit configuré et sondé (`probe_audit_log`), table `tool_approvals` sondée (`probe_approvals_table`), politique de permission cohérente. Une écriture exige la chaîne d'approbation (`source` = `approved_action` / `approval_service` et `pending_action_id`) : l'exécution directe via `/tools/{name}/execute` est refusée et journalisée. Un audit manquant après écriture est signalé. Statut exposé par `/tools/config` (`write_activation`) et dans la page Outils.
- Tests unitaires sans base ni Ollama, tests d'intégration séparés, CI GitHub Actions (`python -m app.migrations.run`).
- Historique par session : chaque session de conversation (`conversation_sessions`, `007_conversation_sessions.sql`) regroupe ses échanges et conserve un résumé de fin en base (`POST /sessions/{id}/end`, `GET /sessions`, `GET /sessions/{id}`). Le Chat envoie un identifiant de session et propose « Terminer la session » ; la page Historique affiche les sessions et leur résumé.
- Panneau de plans : la page Plans lance `/plan` depuis l'interface, affiche les étapes et permet de les enregistrer (`POST /plans` accepte des `steps` déjà générées, sans rappeler Qwen).
- Recherche sémantique dans l'interface : la page Mémoire interroge `GET /memories/semantic` (Qdrant) et affiche les souvenirs proches d'une question avec leur score de proximité.
- Recherche web dans `search_agent` : si `ATHENA_WEB_SEARCH_ENABLED=true`, l'agent ajoute des résultats DuckDuckGo (source `web`, avec `url`) aux résultats locaux ; délai réglable avec `ATHENA_WEB_SEARCH_TIMEOUT`. Une panne web est tolérée.
- Contrôle du PC : outil `run_command` (niveau écriture) limité à une liste blanche de commandes (`ATHENA_ALLOWED_COMMANDS`, vide par défaut) et aux dossiers autorisés (`ATHENA_ALLOWED_DIRS`), sans shell, avec délai maximal (`ATHENA_COMMAND_TIMEOUT`) et sortie tronquée. Il exige l'activation des écritures et la chaîne d'approbation.
- Interaction vocale locale : si `ATHENA_VOICE_ENABLED=true`, le Chat permet de dicter (`POST /voice/transcribe`, `faster-whisper`) et de lire la réponse à voix haute (`POST /voice/speak`, `pyttsx3`) ; état via `GET /voice/status`. Dépendances optionnelles dans `requirements-voice.txt`.

## Prochaines étapes

### Court terme

1. ~~Historique par session : résumé de fin de conversation conservé en base.~~ (fait)

### Moyen terme

6. ~~**Panneau de plans** : lancer `/plan` depuis l'interface et afficher les étapes.~~ (fait)
7. ~~**Recherche sémantique dans l'interface** : afficher les souvenirs Qdrant proches d'une question.~~ (fait)
8. ~~**Recherche web dans `search_agent`** : ajouter une source externe, activable par variable d'environnement.~~ (fait)

### Long terme

9. ~~**Contrôle du PC** derrière une liste blanche de commandes et de dossiers.~~ (fait)
10. ~~**Interaction vocale** : reconnaissance et synthèse locales.~~ (fait)
11. **Vision locale** : lecture d'une capture d'écran par un modèle Ollama dédié.
12. **Automatisations** : tâches planifiées avec journal d'exécution.

## Hors périmètre pour l'instant

- Application mobile native.
- Comptes multiples ou foyer partagé.
- Synchronisation cloud.
