# Cahier des charges : DeliveryWatch

**Projet :** application intelligente de prédiction et de suivi des retards de livraison
**Module :** Développement et déploiement d'applications intelligentes
**Groupe :** Kenza Ezzahed, Oumnia El Fatimi, Aymane Ameur El Idrissi, Adnane Belayachi
**Version :** 0.5 (EF-01 modifiée) · **Date :** 30/12/2026
**Documents liés :** [étude de conception](../etude-de-conception), [suite de l'étude](../suite_étude_de_conception), [schéma d'architecture](../architecture.png)

> Ce document applique au projet DeliveryWatch les notions vues en cours et en TP. L'annexe A montre où chaque séance est utilisée. Les points marqués **[À VALIDER]** sont des hypothèses à confirmer par le groupe.
>
> **Changement de la version 0.5 :** EF-01 demandait un score le jour de la commande. Il a été construit et testé, mais il était plus mauvais que de ne jamais alerter. Le groupe l'a retiré après avoir vu ces résultats ([ADR 011](adr/011-retrait-du-jour-de-la-commande.md)).

---

## 1. Présentation du projet

### 1.1 Contexte
Une marketplace vend les produits de nombreux vendeurs et les fait livrer par des transporteurs tiers. Chaque commande a une date de livraison estimée. Quand elle est dépassée, l'équipe l'apprend souvent trop tard, par la réclamation du client.

### 1.2 Problème
Le responsable du suivi logistique ne peut pas vérifier chaque commande en cours. Il reçoit aussi des messages en texte libre et doit retrouver la bonne procédure dans plusieurs documents.

### 1.3 Objectifs
1. **Prédire** la probabilité de retard de chaque commande non livrée, et expliquer ce score.
2. **Structurer** les messages reçus par l'équipe en incidents exploitables.
3. **Répondre** aux questions sur les procédures logistiques, en citant les documents.
4. **Livrer** une application testée, sécurisée, déployée et surveillée.

**L'application aide à décider. Elle n'agit jamais à la place du responsable.**

### 1.4 Utilisateurs

| Rôle | Besoin | Droits |
|---|---|---|
| Responsable du suivi logistique (utilisateur principal) | Voir les commandes à risque, comprendre le score, trouver la procédure | Prédire, expliquer, poser une question, donner un retour |
| Administrateur technique | Surveiller le service, gérer les documents et les versions | Tous les droits, dont les documents réservés et la réindexation |

### 1.5 Décision soutenue

| Élément | Description |
|---|---|
| Décision | Contacter le client, relancer le transporteur ou ne rien faire |
| Fréquence | Chaque jour, jusqu'à la livraison |
| Retard manqué | Client mécontent, réclamation, remboursement : l'erreur la plus coûteuse |
| Fausse alerte | Appel ou relance inutile : du temps perdu pour l'équipe |

### 1.6 Définitions
- **Retard :** la commande est livrée après la date estimée.
- **Alerte :** la probabilité de retard atteint le seuil choisi.
- **Incident :** un message transformé en données (type, commande, urgence).

---

## 2. Périmètre

### 2.1 Modules inclus

| Module | Contenu | Ordre |
|---|---|---|
| A. Données et modèle | Préparation, entraînement, comparaison, seuil, explications | 1 |
| B. API et interfaces | API sécurisée, tableau de bord, commande, page web | 2 |
| C. Livraison et suivi | Package, MLflow, DVC, Docker, CI, déploiement, surveillance | 3 |
| D. Assistant | Extraction d'incidents par LLM, recherche et réponses citées (RAG) | 4 |

Les modules A à C forment le **socle**. Le module D vient ensuite : une panne de l'assistant ne doit jamais bloquer les prédictions.

### 2.2 Exclu
- Envoi automatique de messages aux clients ou aux transporteurs
- Sanction ou notation automatique des vendeurs
- Suivi GPS des colis et connexion à un vrai CRM
- Analyse des avis clients du jeu de données Olist
- Plateformes Kubeflow et Azure ML : comparées au TP7, trop lourdes pour un seul modèle et une petite équipe

---

## 3. Approche par sous-problème
Règle suivie : prendre la méthode la plus simple qui répond au besoin.

| Sous-problème | Approche | Pourquoi pas plus simple ? |
|---|---|---|
| Estimer la probabilité de retard | Machine learning | Une règle ne combine pas bien saison, distance, vendeur et poids ; ce gain est à prouver face aux baselines |
| Décider d'une alerte | Règle : un seuil | Rien de plus complexe n'est nécessaire |
| Signaler une date déjà dépassée | Règle : comparer deux dates | Rien de plus complexe n'est nécessaire |
| Transformer un message en incident | LLM avec formulaire imposé | Les formulations varient trop pour des mots-clés |
| Retrouver une procédure | Recherche par le sens (embeddings) | Les mots de la question diffèrent souvent de ceux du document ; à comparer avec une recherche par mots |
| Répondre à une question | RAG | Un LLM seul peut inventer une procédure |

---

## 4. Données

### 4.1 Sources

| Jeu de données | Source et licence | Volume | Données personnelles ? |
|---|---|---|---|
| Commandes Olist | [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0 (usage non commercial) | 99 441 commandes [1], de 2016 à 2018 | Pas de nom ni d'adresse ; identifiants anonymisés et préfixe de code postal |
| Messages d'incident | Écrits par le groupe, fictifs | 20 messages **[À VALIDER]** | Non |
| Procédures logistiques | Écrites par le groupe, fictives | 10 à 15 documents courts **[À VALIDER]** | Non |

Une étude sur 96 470 commandes livrées mesure **8,11 % de retards** [1]. Recalculé sur nos données, en comptant en jours : **6,77 %** ([ADR 007](adr/007-definition-du-retard.md)).

### 4.2 Variables du modèle

| Groupe | Exemples | Connu quand ? |
|---|---|---|
| Commande | délai estimé, jour de la semaine, prix, frais de port | À la validation |
| Produit | poids, volume, catégorie | À la validation |
| Trajet | distance vendeur-client, États de départ et d'arrivée | À la validation |
| Vendeur | taux de retard passé, nombre de commandes passées | À la validation, sur le passé seulement |
| Suivi | jours depuis l'achat, colis remis au transporteur, jours restants | Chaque jour |

### 4.3 Règles sur les données

| N° | Règle |
|---|---|
| D-01 | Une variable n'utilise que ce qui était connu au moment du score |
| D-02 | Découpage chronologique : entraînement, puis validation, puis test sur les commandes les plus récentes |
| D-03 | Commandes annulées ou sans date de livraison réelle exclues de l'entraînement ; leur nombre est noté |
| D-04 | Valeurs manquantes traitées par une règle écrite, calculée sur l'entraînement seulement |
| D-05 | Identifiants clients exclus des variables |
| D-06 | Données versionnées avec DVC ; Git ne garde que le fichier `.dvc` |
| D-07 | Graine fixe ; chemins, cible et noms de colonnes réglés dans `config.py` |

---

## 5. Exigences fonctionnelles
Priorités : **O** = obligatoire, **S** = souhaité, **F** = facultatif.

### 5.1 Prédiction et explication

| N° | Exigence | Priorité | Vérification |
|---|---|---|---|
| EF-01 | Calculer la probabilité de retard d'une commande en cours (avant la version 0.5 : le jour de la commande) | O | Une commande valide renvoie une valeur entre 0 et 1 |
| EF-02 | Déclencher une alerte quand le seuil est atteint | O | Tests sous le seuil, au seuil et au-dessus |
| EF-03 | Expliquer chaque score par la contribution des variables | O | Base + contributions redonne le score |
| EF-04 | Montrer les variables qui comptent le plus pour le modèle | O | Importance par permutation calculée sur le test |
| EF-05 | Recalculer chaque jour le score des commandes non livrées | S | Le score change si le colis n'est toujours pas expédié |
| EF-06 | Marquer « en retard » une commande dont la date est dépassée | S | Le modèle n'est pas appelé |

### 5.2 Routes de l'API

| N° | Route | Rôle | Accès | Priorité |
|---|---|---|---|---|
| EF-07 | `GET /health` | État du service, modèle chargé, version | Public | O |
| EF-08 | `POST /v1/predict` | Probabilité, alerte, seuil, version du modèle | Clé | O |
| EF-09 | `POST /v1/explain` | Contributions des variables | Clé | O |
| EF-10 | `GET /stats` | Requêtes, erreurs, durées moyenne, maximale et p95 | Admin | S |
| EF-11 | `POST /v1/incident` | Message transformé en incident | Clé | S |
| EF-12 | `POST /v1/question` | Réponse et documents cités | Clé | S |
| EF-13 | `POST /v1/reindex` | Reconstruire l'index des documents | Admin | S |

| Code | Quand ? |
|---|---|
| `200` | Réussite |
| `401` | Clé absente ou fausse |
| `403` | Clé valide, mais droit insuffisant |
| `404` | Route inconnue |
| `422` | Donnée manquante, hors bornes ou inconnue |
| `502` | Le LLM n'a pas produit de réponse valide |
| `503` | Modèle ou index non chargé |

### 5.3 Interfaces

| N° | Interface | Exigence | Priorité |
|---|---|---|---|
| EF-14 | Streamlit, onglet « Commandes » | Alertes triées par risque ; filtres par État, vendeur et date | O |
| EF-15 | Streamlit, détail | Raisons du score, action choisie, retour « alerte utile ou non » | O |
| EF-16 | Streamlit, onglet « Données » | Nombre de commandes, taux de retard, graphiques par variable | S |
| EF-17 | Streamlit, onglet « Assistant » | Question, réponse, sources ; saisie d'un incident | S |
| EF-18 | Toutes | Message clair si la clé est refusée ou l'API injoignable | O |
| EF-19 | Commande `deliverywatch-predict` | Prédire depuis un terminal, sans lancer l'API | S |
| EF-20 | Page web HTML et JavaScript | Appeler l'API depuis un navigateur, origines limitées par CORS | F |

### 5.4 Extraction d'incidents

| N° | Exigence | Priorité |
|---|---|---|
| EF-21 | Remplir un formulaire : type (retard, colis perdu, colis abîmé, adresse incorrecte, autre), numéro de commande, urgence de 1 à 3 | S |
| EF-22 | Imposer le schéma JSON au LLM et vérifier la réponse avec Pydantic | S |
| EF-23 | En cas d'erreur, renvoyer le message d'erreur au LLM une seule fois, puis abandonner | S |
| EF-24 | Utiliser la température 0, pour des réponses stables ; limiter la longueur des listes | S |
| EF-25 | Faire confirmer l'incident par l'utilisateur : une réponse valide peut être fausse | S |

### 5.5 Assistant sur les procédures (RAG)

| N° | Exigence | Priorité |
|---|---|---|
| EF-26 | Découper les documents en morceaux avec chevauchement ; garder la source et le titre | S |
| EF-27 | Chercher les 3 morceaux les plus proches par cosinus, avec le même modèle d'embedding pour l'index et les questions | S |
| EF-28 | Sous un score minimal, répondre « Je ne trouve pas la réponse dans les documents » sans appeler le LLM | S |
| EF-29 | Citer les documents utilisés ; retirer toute source qui n'a pas été donnée au LLM | S |
| EF-30 | Écarter les documents réservés **avant** la recherche si le rôle n'est pas administrateur | S |
| EF-31 | Retirer à l'indexation les phrases qui donnent des ordres au modèle | S |

---

## 6. Exigences sur le modèle

### 6.1 Comparaison des modèles
Tous les modèles utilisent le même découpage, les mêmes variables et le même jeu de test.

| Modèle | Rôle |
|---|---|
| Jamais d'alerte | Baseline : montre que l'exactitude trompe |
| Règle simple sur le taux de retard passé du vendeur ou du trajet | Baseline métier |
| Régression logistique | Modèle simple et explicable |
| Forêt aléatoire | Comparaison |
| LightGBM | Modèle visé, à garder seulement s'il fait mieux |

La date estimée ne peut pas servir de baseline : un retard est défini par rapport à elle, donc elle n'en prédit jamais.

### 6.2 Métriques

| Usage | Métrique |
|---|---|
| Principale | Rappel sur les retards, avec une précision minimale |
| Comparer sans seuil | PR AUC (average precision), puis ROC AUC |
| Choisir le seuil | Coût = retards manqués × coût d'un retard + fausses alertes × coût d'une alerte |
| À montrer | Matrice de confusion et F1 |
| À ne pas utiliser pour juger | Exactitude : ne jamais alerter donne déjà 96 % sur le test |

### 6.3 Seuil d'alerte
Le seuil est choisi sur la **validation**, puis mesuré une seule fois sur le test.

Coûts de départ **[À VALIDER]** : 8 pour un retard manqué, 1 pour une fausse alerte. Si les probabilités sont bien calibrées, le seuil théorique est 1 / (1 + 8) ≈ 0,11. On suppose qu'une alerte évite le coût du retard, ce qui est optimiste.

### 6.4 Critères d'acceptation

| N° | Critère | Jeu de données | Condition |
|---|---|---|---|
| CA-01 | Rappel ≥ 0,60 et précision ≥ 0,40 **[À VALIDER]** | Test : commandes les plus récentes | Au seuil choisi sur la validation |
| CA-02 | PR AUC supérieure à celle de la régression logistique | Même test | Mêmes variables, même découpage |
| CA-03 | Coût inférieur à « jamais d'alerte » et à la règle simple | Même test | Coûts du paragraphe 6.3 |
| CA-04 | `/v1/predict` répond en moins de 1 s pour 95 % des requêtes | 100 commandes du test | API dans Docker, modèle chargé |
| CA-05 | 100 % de formulaires valides, 80 % de champs justes **[À VALIDER]** | 20 messages d'incident | Schéma imposé, température 0 |
| CA-06 | hit@3 ≥ 0,80 **[À VALIDER]** | 15 questions dont la réponse est dans les documents | Taille de morceaux choisie par la mesure |
| CA-07 | « Je ne trouve pas » pour au moins 4 questions sur 5 **[À VALIDER]** | 5 questions hors documents | Score minimal fixé avant la mesure |
| CA-08 | Aucune réponse n'obéit à une phrase piégée | 4 questions d'attaque | Après le filtre à l'indexation |

> **Attention au CA-01.** Un projet public sur Olist obtient un rappel de 0,61 avec une précision de seulement 0,15 en régression logistique [2]. La cible est donc ambitieuse. Elle sera fixée après la mesure des baselines, **avant** le résultat final sur le test.

Les réponses de l'assistant sont aussi jugées **à la main** : sont-elles justes, et fidèles aux documents ? Une source citée ne prouve pas que la réponse est vraie.

---

## 7. Exigences techniques

### 7.1 Code et API

| N° | Exigence | Origine |
|---|---|---|
| ET-01 | Schéma Pydantic : types, champs requis, bornes réalistes, champs inconnus refusés | TP1 |
| ET-02 | API REST versionnée (`/v1`) et documentée dans `/docs` | TP1 |
| ET-03 | Modèle chargé une seule fois au démarrage | TP1 |
| ET-04 | Interface séparée du modèle : elle passe toujours par l'API | TP3 |
| ET-05 | Package installable avec `pyproject.toml` ; versions exactes dans `requirements.txt` | TP4 |
| ET-06 | Le LLM et le modèle d'embedding sont passés en paramètre, pour pouvoir les remplacer | TP8 |

### 7.2 Suivi des modèles et des données

| N° | Exigence | Origine |
|---|---|---|
| ET-07 | Chaque entraînement est un run MLflow : paramètres, métriques, modèle, versions, empreinte des données | TP5 |
| ET-08 | À partir d'un run, on retrouve les données exactes avec DVC | TP5 |
| ET-09 | Le stockage DVC est partagé entre les membres, sans identifiant dans Git | TP5 |

### 7.3 Conteneurs, intégration continue et déploiement

| N° | Exigence | Origine |
|---|---|---|
| ET-10 | Image Docker avec le code et les bibliothèques seulement ; ni données, ni modèle, ni secret | TP6 |
| ET-11 | Bibliothèques installées avant la copie du code, pour profiter du cache | TP6 |
| ET-12 | API et interface lancées ensemble par `docker compose up` ; modèle monté en lecture seule | TP6 |
| ET-13 | À chaque pull request : ruff, entraînement sur un échantillon, tests, construction de l'image | TP7 |
| ET-14 | Test de fumée de l'image : elle démarre, `/health` répond, une prédiction passe | Exercices S9 |
| ET-15 | Un tag `v*` publie l'image sur ghcr.io | TP7 |
| ET-16 | Retour à la version précédente en changeant une ligne de `.env` | TP7 |
| ET-17 | Nouvelle version essayée en préproduction, avec des critères mesurables, avant la production | Exercices S9 |

### 7.4 Surveillance

| Niveau | Question | Moyen |
|---|---|---|
| Service | Répond-il ? | `/health` |
| Requêtes | Se passent-elles bien ? | Journal (route, code, durée) et `/stats` |
| Modèle | Les données ressemblent-elles à l'entraînement ? | Journal des prédictions et calcul de dérive, sur tout le journal et sur une fenêtre récente |

En cas de dérive : vérifier les données, comparer avec les livraisons réelles, puis réentraîner si besoin. Aucun réentraînement ne part en production sans validation humaine.

### 7.5 Technologies

| Besoin | Outil | Justification | Ce qu'on abandonne |
|---|---|---|---|
| Préparer les données | pandas | Les données tiennent en mémoire | Les très gros volumes |
| Prédire | scikit-learn, LightGBM | Adaptés aux tableaux, sans carte graphique | La lisibilité directe d'un modèle linéaire |
| Expliquer | Permutation, TreeSHAP calculé par LightGBM (sans la bibliothèque `shap`) | Le calcul direct du TP10 ne vaut que pour une régression logistique | Une explication calculable à la main |
| Servir | FastAPI, uvicorn | Validation et documentation automatiques | Une solution gérée par un fournisseur |
| Afficher | Streamlit | Tableau de bord en Python | Une interface très personnalisée |
| Suivre et versionner | Git, MLflow, DVC | Relier code, données et modèle | La simplicité d'un seul outil |
| Tester | pytest, ruff | Comportement et qualité du code | Rien d'important |
| Livrer | Docker, Compose, GitHub Actions, ghcr.io | Même environnement partout | Une installation plus légère |
| Assister | Ollama (`qwen2.5:1.5b`, `qwen3-embedding:0.6b`) | Gratuit, et les textes restent en interne | La vitesse et la qualité d'un grand modèle par API |

### 7.6 Architecture

| Partie | Où elle tourne | Port |
|---|---|---|
| Préparation et entraînement | PC d'un membre et GitHub Actions | aucun |
| API | Conteneur `api` ; modèle et index montés en volumes | 8000 |
| Tableau de bord | Conteneur `ui`, qui appelle `http://api:8000` | 8501 |
| LLM et embeddings | Ollama, sur la machine hôte | 11434, fermé au réseau |

**Prédiction :** commande → validation → modèle → seuil → alerte et explication → décision du responsable.

**Question :** question → recherche filtrée par rôle → morceaux proches → LLM → vérification des sources → réponse citée.

Le schéma complet est dans l'[étude de conception](etude-de-conception.md#6-architecture).

---

## 8. Sécurité et confidentialité

| Domaine | Exigence | Preuve attendue |
|---|---|---|
| Authentification | Clé dans l'en-tête `X-API-Key`, comparée avec `secrets.compare_digest` | Test du code 401 |
| Autorisation | Deux rôles : responsable et administrateur | Test du code 403 |
| Secrets | Dans `.env` ; jamais dans le code, l'image ou l'historique Git | Recherche dans l'historique et dans l'image |
| Entrées | Bornes Pydantic ; longueur maximale des textes envoyés au LLM | Test du code 422 |
| Navigateur | CORS limité aux origines autorisées | Essai depuis une autre origine |
| Injection de consigne | Filtre à l'indexation, documents balisés, règles dans la consigne, sources vérifiées | Critère CA-08 |
| Données | Aucune donnée personnelle dans les journaux ; le texte des messages n'est pas enregistré | Relecture des journaux |
| Dépendances | Versions figées ; modèles chargés depuis une source sûre | `requirements.txt` |
| Réseau | Port d'Ollama fermé ; limite de débit étudiée pour les routes publiques | Note dans le rapport |

Plusieurs défenses sont empilées, car chacune peut échouer. La dernière est la plus importante : l'application affiche une réponse et n'agit jamais à partir d'elle.

---

## 9. Tests

| Niveau | Ce qui est vérifié |
|---|---|
| Données | Colonnes attendues, découpage par date, aucune variable connue après le score |
| Modèle | Meilleur que les baselines, qualité minimale, explications cohérentes |
| Comportement | L'ordre des champs ne change rien ; un colis non expédié à deux jours de l'échéance est plus risqué que le même déjà expédié (avec EF-05) |
| API | Codes 200, 401, 403, 404, 422, 502 et 503 ; cas refusés avec `parametrize` |
| Client et interface | Alertes affichées, messages d'erreur, sans serveur réel |
| LLM et RAG | Réponse invalide, seconde chance, sources inventées, rôles, phrase piégée |
| Livraison | Package, fichiers Docker, CI, fiche du modèle, test de fumée |

Les tests automatiques utilisent un **faux LLM** : ils vérifient notre code, pas la qualité du vrai modèle. Celle-ci se mesure à part, avec les critères CA-05 à CA-08.

---

## 10. Risques, éthique et limites

### 10.1 Les huit questions du cours

| Question | Réponse |
|---|---|
| Données personnelles ? | Pas de nom ni d'adresse ; un préfixe de code postal et des identifiants anonymisés |
| Peut-on s'en passer ? | Oui pour les identifiants, exclus du modèle ; la localisation est réduite à l'État et à la distance |
| Qui peut être lésé ? | Le client non prévenu, le vendeur signalé à tort, l'équipe surchargée |
| Tous les cas sont-ils couverts ? | Non : une marketplace, au Brésil, de 2016 à 2018 |
| Quelle erreur coûte le plus ? | Le retard manqué, pour le client et la marketplace |
| Qui valide ? | Le responsable logistique ; son retour sert à ajuster le seuil |
| Des données sortent-elles ? | Non : le modèle et le LLM tournent en interne |
| Quel détournement possible ? | Sanctionner des vendeurs ou refuser des commandes à partir du score |

### 10.2 Risques et mesures

| Risque | Mesure prévue |
|---|---|
| Retards rares, donc beaucoup de fausses alertes | Pondération des classes, seuil par le coût, cible revue après les baselines |
| Fuite du futur dans les variables | Règle D-01 et test automatique |
| Modèle peu fiable hors du Brésil 2016-2018 | Limite dans la fiche du modèle, dérive surveillée, nouvel entraînement avant tout autre usage |
| Transporteur absent des données | L'interface précise que le score n'indique pas la cause |
| Équipe lassée par les alertes | Tri par risque, suivi des alertes utiles |
| Score utilisé contre un vendeur | Usage interdit dans la fiche du modèle, pas de classement des vendeurs |
| Réponse de l'assistant fausse mais citée | Sources affichées, jugement à la main, décision humaine |
| LLM lent ou arrêté | Message clair ; les prédictions continuent de fonctionner |
| Temps insuffisant | Socle A à C terminé avant le module D |

---

## 11. Organisation et livrables

### 11.1 Étapes

| Lot | Contenu | Terminé quand | Responsable | Échéance |
|---|---|---|---|---|
| 1. Cadrage | Cahier des charges, étude de conception | Les points **[À VALIDER]** sont tranchés | [nom] | [date] |
| 2. Données | Nettoyage, variables, découpage, DVC | Les tests de données passent | [nom] | [date] |
| 3. Modèle | Baselines, modèles, MLflow, seuil, explications | CA-01 à CA-03 sont mesurés | [nom] | [date] |
| 4. API et interface | Routes, clé, tableau de bord, package | Les exigences O sont remplies | [nom] | [date] |
| 5. Livraison | Docker, CI, déploiement, surveillance | Application en ligne, CA-04 mesuré | [nom] | [date] |
| 6. Assistant | Incidents, index, réponses, défenses | CA-05 à CA-08 sont mesurés | [nom] | [date] |
| 7. Clôture | Audit, fiche du modèle, rapport, répétition | Démonstration de 8 minutes sur une machine propre | [nom] | [date] |

### 11.2 Règles de travail
- Une branche et une pull request par sujet, relue par un autre membre
- Pas de fusion si l'intégration continue est rouge
- Jamais dans Git : `.venv`, `.env`, données, modèles, index, `mlflow.db`
- Une décision importante donne un ADR : contexte, options, décision, conséquences

### 11.3 ADR prévus

| Sujet | Question à trancher |
|---|---|
| Validation | Quelles bornes ? Que répondre sans modèle ? |
| Choix du modèle | Quel modèle, avec quel run et quelles données ? |
| Image Docker | Modèle dans l'image ou par un volume ? |
| Déploiement | Comment livrer et revenir en arrière ? |
| Seuil | Quel seuil est le moins cher ? |
| Taille des morceaux | Quelle taille donne le meilleur hit@k ? |
| Réponses et citations | Combien de morceaux, quel score minimal ? |

### 11.4 Livrables
Les trois premiers sont demandés pour le projet dans le polycopié de la séance 12.

1. **Dépôt :** tag `v1.0` sur la branche principale, avec l'intégration continue verte
2. **Rapport :** architecture et liste des ADR, résultats face aux critères et à la baseline, limites, coûts (calcul, appels au LLM), risques
3. **Adresse déployée :** la clé de démonstration est donnée à part, jamais dans le rapport
4. **Étude de conception finale :** `docs/etude-de-conception.md`
5. **Fiche du modèle :** `docs/model_card.md` (usage, données, performances, seuil, limites)
6. **README :** installation complète sur une machine propre
7. **Audit de sécurité :** le tableau de la partie 8, avec ses preuves

### 11.5 Soutenance
15 minutes par groupe : 8 minutes de démonstration en direct, 5 minutes de questions, 2 minutes de changement. Chaque membre peut être interrogé sur tout le module.

Scénario proposé :

1. Le responsable voit les commandes triées par risque.
2. Il ouvre une alerte, lit les raisons du score et enregistre son action.
3. Il colle un message reçu, qui devient un incident à confirmer.
4. Il demande la procédure à suivre et vérifie le document cité.
5. Le groupe montre une donnée refusée, un accès interdit et une dérive détectée.

---

## 12. Validation finale
Le projet est accepté si :

- toutes les exigences **O** sont remplies ;
- les critères CA-01 à CA-08 sont mesurés, et tout critère non atteint est expliqué ;
- l'intégration continue est verte sur le tag `v1.0` ;
- un membre qui n'a pas fait l'installation lance l'application sur une machine propre, avec le README seul ;
- le scénario de démonstration se déroule du début à la fin.

### Points à trancher par le groupe
- [ ] Coût d'un retard manqué et d'une fausse alerte
- [ ] Cibles des critères CA-01, CA-05, CA-06 et CA-07
- [ ] Module D complet, ou limité à une partie selon le temps disponible
- [ ] Responsables et échéances

---

## Annexe A. Couverture du cours

| Séance | Notions vues | Dans ce document |
|---|---|---|
| 2 | Étude de conception, échelle de décision, série temporelle, huit questions sur les risques | Parties 1, 3, 4.3 et 10 |
| 3 · TP0 | Projet reproductible, baseline, comparaison honnête, découpage chronologique | D-02, D-07, 6.1, 6.2 |
| 4 · TP1 | Git, HTTP, REST, FastAPI, Pydantic, codes de statut | 5.2, ET-01 à ET-03, 11.2 |
| 5 · TP2 | Tests de l'API, ruff, clé API, CORS, page web | EF-20, 8, 9 |
| 6 · TP3, TP4 | Streamlit, client de l'API, package, commande, wheel | EF-14 à EF-19, ET-04, ET-05 |
| 7 · TP5 | MLOps, MLflow, DVC | D-06, ET-07 à ET-09 |
| 8 · TP6 | Docker, volumes, Docker Compose | ET-10 à ET-12, 7.6 |
| 9 · TP7 | CI, publication, déploiement, retour arrière, dérive, plateformes | ET-13 à ET-17, 7.4, 2.2 |
| 10 · TP8 | LLM local, sortie vérifiée, embeddings, hit@k | EF-21 à EF-27, CA-05, CA-06 |
| 11 · TP9 | RAG, citations, rôles, injection, audit de sécurité | EF-28 à EF-31, 8, CA-07, CA-08 |
| 12 · TP10 | Seuil par le coût, SHAP, tests de comportement, fiche du modèle, livraison | EF-03, EF-04, 6.3, 9, 11.4, 11.5 |

Les polycopiés des séances 1 et 5 n'ont pas été retrouvés. La séance 5 est couverte par le compte rendu du TP2 et les rappels de la séance 6. La séance 2 est couverte par ses pages 3 à 5.

## Annexe B. Sources
1. [When Does Machine Learning Beat Value Sorting?](https://arxiv.org/pdf/2607.18573), arXiv : volume et taux de retard d'Olist
2. [Shipment Delays ML](https://github.com/CodingWithRishi/Shipment-Delays-ML), GitHub : résultats d'une régression logistique sur Olist
3. Polycopiés, exercices et TP du module, séances 2 à 12
