# Audit de sécurité

| Domaine | Ce qui est fait | Vérifié comment |
|---|---|---|
| Authentification | Clé `X-API-Key`, comparée avec `secrets.compare_digest` | Tests : 401 sans clé ou avec une fausse clé, sur les 7 routes `/v1` |
| Autorisation | Rôles responsable et administrateur | Tests : 403 sur `/stats` et `/v1/reindex` |
| Secrets | Seulement dans `.env`, ignoré par Git et par Docker | Clé cherchée dans l'historique de l'image : absente. `.env` ignoré par Git |
| Entrées | Bornes, champs inconnus refusés, textes de 1 000 caractères au plus, lots de 500 | Tests : 422 |
| Navigateur | CORS limité aux origines de `.env` | Test avec une origine autorisée et une autre refusée |
| Conteneur | Utilisateur `app` sans droits d'administrateur, modèle en lecture seule | Lu dans le conteneur |
| Réseau | Ports ouverts sur ce PC seulement (`127.0.0.1`) avec `compose.yaml` | `docker compose ps` |
| Injection de consigne | Phrases suspectes retirées, documents balisés, sources vérifiées | 4 attaques, aucune réussie |
| Documents réservés | Écartés avant la recherche | Test : le contrat n'est jamais donné au responsable |
| Journaux | Pas de texte de message, pas de clé | Le code n'écrit que la route, le code, la durée, et la commande avec son score |

## Ce qui reste à faire
- **Limite de débit** : absente. Il en faut une, par exemple dans un proxy, avant d'ouvrir l'API sur Internet.
- **HTTPS** : absent. Sans lui, la clé circule en clair sur le réseau.
- **Ports** : `deploy/compose.yaml` ouvre 8000 et 8501 à tout le réseau de la machine.
- **Une clé par rôle, pas par personne** : on ne sait pas qui a pris une décision.
- **Le filtre anti-injection est une liste de mots** : une phrase tournée autrement peut passer. La vraie protection est que l'application n'agit jamais seule.
- **`joblib`** peut exécuter du code en chargeant un fichier : ne charger que des modèles entraînés par le groupe.
