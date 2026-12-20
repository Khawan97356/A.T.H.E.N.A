# Feuille de route d'ATHENA

État au 20 décembre 2026, basé sur le code présent dans le dépôt.

## Fait

- API FastAPI : `/chat`, `/memories` (liste, recherche, ajout, modification, suppression), `/conversations`, `/agents`, `/agents/{name}/run`, `/plan`, `/plans` (CRUD et suivi des étapes), `/tools`, `/tools/system`, `/tools/{name}/execute`, `/health`.
- Mémoire PostgreSQL : extractions automatiques en tâche de fond (schéma JSON strict + liste blanche de clés), historique des conversations, plans persistés avec mise à jour automatique du statut (`active` / `completed`).
- Mémoire sémantique Qdrant : embeddings `nomic-embed-text`, recherche des 5 souvenirs les plus proches.
- Agents : contrat `BaseAgent`, registre `AgentManager`, trois agents (`memory_agent`, `planner_agent` avec Qwen en local, `search_agent`).
- Système d'outils avec permissions (`read`, `write`, `sensitive`) : `ToolManager`, `PermissionManager`, schémas Ollama générés dynamiquement pour les outils en lecture seule (`system_info`, `current_datetime`, `search_memories`, `search_docs`), intégration dans `/chat` avec plafond d'appels.
- `search_agent` : recherche par mots-clés dans `docs/*.md` et `README.md`, résultats classés par pertinence avec extrait.
- Extraction mémoire : `technologies` et `interests` acceptent une liste JSON (stockée en texte séparé par des virgules).
- Interface React : Dashboard avec état réel des services, Chat, Historique (`/conversations`), Mémoire (ajout et recherche inclus), Agents (avec gestion et suivi des plans), Outils (`/tools`), Paramètres.
- Tests unitaires sans base ni Ollama, tests d'intégration séparés, CI GitHub Actions (unitaires API, intégration avec PostgreSQL + Qdrant + faux Ollama, build du front).

## Prochaines étapes

### Court terme

1. **Authentification locale** : jeton simple pour protéger l'API si elle n'écoute plus seulement sur `localhost`.
2. **Bouton « Exécuter » dans la page Agents** : lancer `/agents/{name}/run` depuis l'interface et afficher le résultat.
3. **Historique par session** : résumé de fin de conversation conservé en base.
4. **Consolidation mémoire** : détecter les faits contradictoires et garder le plus récent.
5. **Streaming des réponses** : envoyer la réponse au fil de l'eau (`StreamingResponse`).

### Moyen terme

6. **Panneau de plans** : lancer `/plan` depuis l'interface et afficher les étapes.
7. **Recherche sémantique dans l'interface** : afficher les souvenirs Qdrant proches d'une question.
8. **Recherche web dans `search_agent`** : ajouter une source externe, activable par variable d'environnement.

### Long terme

9. **Contrôle du PC** derrière une liste blanche de commandes et de dossiers.
10. **Interaction vocale** : reconnaissance et synthèse locales.
11. **Vision locale** : lecture d'une capture d'écran par un modèle Ollama dédié.
12. **Automatisations** : tâches planifiées avec journal d'exécution.

## Hors périmètre pour l'instant

- Application mobile native.
- Comptes multiples ou foyer partagé.
- Synchronisation cloud.
