# Étude de conception : DeliveryWatch

Groupe : Kenza Ezzahed, Oumnia El Fatimi, Aymane Ameur El Idrissi, Adnane Belayachi · Version finale · 30/12/2026

## 1. Contexte et utilisateurs
Une marketplace livre avec des transporteurs tiers. L'utilisateur principal est le responsable du suivi logistique.

## 2. Problème et décision
Pour chaque commande en cours : contacter le client, relancer le transporteur ou le vendeur, ou ne rien faire. Un score est calculé chaque jour. Un score dès la commande a été essayé, puis retiré ([ADR 011](adr/011-retrait-du-jour-de-la-commande.md)).
Un retard manqué coûte plus cher (client mécontent, remboursement) qu'une fausse alerte (temps perdu).

## 3. Approche par sous-problème

| Sous-problème | Approche | Pourquoi pas plus simple ? |
|---|---|---|
| Estimer le risque de retard | Machine learning (LightGBM) | La règle « pas encore expédié » trie moins bien : PR AUC 0,161 contre 0,294 |
| Décider d'une alerte | Règle : un seuil et un nombre de jours | Suffisant |
| Date déjà dépassée | Règle : comparer deux dates | Suffisant |
| Lire un message d'incident | LLM avec formulaire imposé | Les formulations varient trop |
| Retrouver une procédure | Recherche par le sens, puis réponse citée (RAG) | Les mots de la question diffèrent de ceux du document |

## 4. Données
Commandes Olist, de 2016 à 2018 : 96 470 commandes livrées, dont 6,77 % en retard ([ADR 007](adr/007-definition-du-retard.md)). Pas de nom ni d'adresse.

- **Variables connues dès la commande (15) :** délais promis et d'expédition, jour de la semaine, prix, frais de port, nombre d'articles et de vendeurs, poids, volume, catégorie, distance, États, passé du vendeur.
- **Variables du suivi (4 de plus) :** jours écoulés, jours restants, colis expédié, jours depuis l'expédition.
- **Pas de fuite du futur :** le passé d'un vendeur ne compte que les commandes dont l'issue était connue ce jour-là. Un test le vérifie.
- **Découpage par date :** 70 % entraînement, 15 % validation, 15 % test, du plus ancien au plus récent.
- **Procédures (12) et messages d'incident (20) :** fictifs, écrits pour le projet.

## 5. Métriques, baselines et critères
Rappel, précision, PR AUC et coût (8 pour un retard manqué, 1 pour une fausse alerte). Baselines : ne jamais alerter, toujours alerter, règle simple.
La date promise n'est pas une baseline : un retard est défini par rapport à elle. Résultats dans le [rapport](rapport.md).

## 6. Architecture

```mermaid
flowchart LR
  subgraph PC["Entraînement (PC ou CI)"]
    O[Olist CSV] --> D[data.py] --> T[train.py] --> M[(models/)]
    T --> ML[MLflow]
    P[corpus/ procédures] --> I[rag/index.py] --> X[(index/)]
  end
  subgraph Docker
    UI[Tableau de bord Streamlit :8501] -- clé API --> API[API FastAPI :8000]
  end
  R[Responsable logistique] --> UI
  UI -- retour : alerte utile ? --> API
  M -- lecture seule --> API
  X --> API
  API --> J[(logs/)] --> S[/stats et drift.py/]
  API <--> OL[Ollama sur le PC : LLM et embeddings]
```

L'interface ne charge jamais le modèle : tout passe par l'API. Si Ollama s'arrête, les prédictions continuent.

## 7. Choix technologiques

| Besoin | Outil | Pourquoi |
|---|---|---|
| Données | pandas | Tout tient en mémoire |
| Prédire et expliquer | scikit-learn, LightGBM | Bons sur les tableaux, sans carte graphique ; contributions exactes incluses |
| Servir | FastAPI, uvicorn | Validation et documentation automatiques |
| Afficher | Streamlit | Tableau de bord en Python |
| Suivre et versionner | Git, MLflow, DVC | Relier code, données et modèle |
| Tester | pytest, ruff | Comportement et style |
| Livrer | Docker, Compose, GitHub Actions, ghcr.io | Même environnement partout |
| Assister | Ollama | Gratuit, et les textes restent sur la machine |

## 8. Risques, éthique, confidentialité
- Les identifiants ne sont pas des variables ; la localisation est réduite à l'État et à la distance.
- Peuvent être lésés : le client non prévenu, le vendeur signalé à tort, l'équipe surchargée d'alertes.
- Le responsable décide toujours. Rien n'est envoyé automatiquement.
- Aucune donnée ne sort de la machine.
- Détournement possible : sanctionner des vendeurs avec le score. C'est interdit dans la [fiche du modèle](model_card.md).

## 9. Limites et hors périmètre
Limites : transporteur inconnu, une seule marketplace, retards rares, probabilités trop hautes, cause du retard inconnue.
Hors périmètre : messages automatiques, GPS, vrai CRM, analyse des avis clients.
