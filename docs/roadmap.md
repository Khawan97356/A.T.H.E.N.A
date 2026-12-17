# Feuille de route d'ATHENA

État au 16 décembre 2026, basé sur le code présent dans le dépôt.

## Fait

- API FastAPI : `/chat`, `/memories` (liste, recherche, ajout, modification, suppression), `/conversations`, `/agents`, `/agents/{name}/run`, `/plan`, `/health`.
- Mémoire PostgreSQL : extractions automatiques en tâche de fond (schéma JSON strict + liste blanche de clés), historique des conversations.
- Mémoire sémantique Qdrant : embeddings `nomic-embed-text`, recherche des 5 souvenirs les plus proches.
- Agents : contrat `BaseAgent`, registre `AgentManager`, trois agents (`memory_agent`, `planner_agent`, `search_agent`).
- Interface React : Dashboard avec état réel des services, Chat, Mémoire (ajout inclus), Agents, Paramètres.
- Tests unitaires sans base ni Ollama, tests d'intégration séparés, CI GitHub Actions (API + build du front).

## Prochaines étapes

### Court terme

1. **Historique dans l'interface** : afficher `/conversations` dans une page ou un panneau du Chat.
2. **Recherche dans la page Mémoire** : brancher le champ de recherche sur `GET /memories/search`.
3. **Vrai `search_agent`** : au minimum une recherche dans la documentation ou le dépôt local.
4. **Extraction mémoire plus riche** : accepter plusieurs valeurs pour `technologies` et `interests` au lieu d'une seule chaîne.
5. **Tests d'intégration en CI** : ajouter un job avec PostgreSQL et Qdrant, et un faux serveur Ollama.

### Moyen terme

6. **Authentification locale** : jeton simple pour protéger l'API si elle n'écoute plus seulement sur `localhost`.
7. **Historique par session** : résumé de fin de conversation conservé en base.
8. **Consolidation mémoire** : détecter les faits contradictoires et garder le plus récent.
9. **Streaming des réponses** : envoyer la réponse au fil de l'eau (`StreamingResponse`).
10. **Panneau de plans** : lancer `/plan` depuis l'interface et afficher les étapes.

### Long terme

11. **Contrôle du PC** derrière une liste blanche de commandes et de dossiers.
12. **Interaction vocale** : reconnaissance et synthèse locales.
13. **Vision locale** : lecture d'une capture d'écran par un modèle Ollama dédié.
14. **Automatisations** : tâches planifiées avec journal d'exécution.

## Hors périmètre pour l'instant

- Application mobile native.
- Comptes multiples ou foyer partagé.
- Synchronisation cloud.
