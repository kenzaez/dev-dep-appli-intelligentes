# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :**G1  ·  **Membres :**EL FATIMI OUMNIA  ·  **Date :**03/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml` : à la racine du dépôt, et non dans `TP/TP7`, car GitHub ne lit les workflows qu'à cet endroit.

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
  image:
    needs: test
    permissions:
      contents: read
      packages: write
    steps:
      - if: startsWith(github.ref, 'refs/tags/v')

```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/Oumnia0/TP7-dev-dep/actions |
| durée | 1m 27s |
| étape en échec | `python -m pytest`  |
| étapes et job « skipped » | le job `image` en entier : il attend que `test` soit vert |
| tests en échec (journal de l'étape rouge) | les 5 tests de `tests/test_monitoring.py`5 échecs, 45 réussites  |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions reste vide, aucun run ne démarre. GitHub cherche les workflows seulement dans `.github/workflows` à la racine du dépôt, il ne regarde pas dans les sous-dossiers.

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Rouge veut dire qu'une étape a échoué . Si on fusionne quand même le code cassé arrive dans main et main ne passe plus les tests

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-03 12:21:56,472 INFO POST /v1/predict 200 71.9 ms
api-1  | INFO:     172.22.0.1:39066 - "POST /v1/predict HTTP/1.1" 200 OK
api-1  | INFO:     172.22.0.1:39066 - "POST /v1/predict HTTP/1.1" 200 OK
```

Réponse de `GET /stats` après vos essais :

```
{"requests":104,"errors":0,"mean_latency_ms":64.9,"by_status":{"200":102,"404":2}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | toutes les variables à « ok », « Pas de dérive. » | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | `temperature_c` : écart 0.76 → DÉRIVE | 1 |


## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/oumnia0/maintai:v0.5.0
```

Sur le PC de déploiement (prénom du membre : (Oumnia)), sortie de `docker compose ps` :

```
NAME                 IMAGE                            COMMAND                  SERVICE   CREATED          STATUS          PORTS         
maintai-prod-api-1   ghcr.io/oumnia0/maintai:v0.5.0   "uvicorn maintai.api…"   api       47 seconds ago   Up 44 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
maintai-prod-ui-1    ghcr.io/oumnia0/maintai:v0.5.0   "python -m streamlit…"   ui        45 seconds ago   Up 42 seconds   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|


Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.02   ok
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Pas de dérive.
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Au sprint 2, le journal contenait 50 relevés normaux et 50 relevés chauds. La moyenne mélangeait les deux, donc l'écart était réduit de moitié. Ici, le PC de déploiement n'a reçu que des relevés chauds : la moyenne est entièrement décalée, donc l'écart est plus grand.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/oumnia0/maintai:v0.5.0` | 0.5.0 | 
| version 2 | `ghcr.io/oumnia0/maintai:v0.5.1` | 0.5.1 | 
| retour arrière | `ghcr.io/oumnia0/maintai:v0.5.0` | 0.5.0 |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut : Docker Desktop, le fichier `compose.yaml`, un fichier `.env` (avec `MAINTAI_IMAGE` et la clé), et le dossier du modèle (`models` et `data`, pris dans l'artefact du run). Il n'y a pas : Python, le code source du projet, ni Git.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

Une page au plus. Complétez le tableau avec la démonstration et vos lectures.

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | sur un PC, avec GitHub pour les tests | sur un cluster Kubernetes | dans le cloud Microsoft Azure |
| Ce qu'il faut installer ou payer | outils gratuits, rien à payer | gratuit, mais il faut un cluster Kubernetes à faire tourner (serveurs et compétences) | abonnement Azure, on paie le calcul à la minute |
| Suivi des expériences | MLflow | intégré aux pipelines (souvent avec MLflow) | intégré à la plateforme |
| Pipeline d'entraînement planifié | simple (lancé par Actions ou à la main) | oui, pipelines planifiés | oui, jobs et pipelines planifiés |
| Mise en service du modèle | image Docker lancée avec `docker compose` | service sur le cluster (par exemple KServe) | endpoint géré par Azure |
| Surveillance | maison : journal, `/stats`, script de dérive | à ajouter soi-même | outils intégrés (dont la dérive des données) |
| Quand ça vaut la complexité | petit projet : un PC, une équipe, un modèle | beaucoup de modèles, ré-entraînement planifié, gros volumes, GPU, plusieurs équipes | l'entreprise est déjà sur Azure et préfère ne pas gérer de serveurs |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Je recommande de garder notre chaîne : elle est gratuite, simple et suffit pour un seul modèle. Je changerais d'avis si le projet grossit : beaucoup de modèles, ré-entraînement régulier, gros volumes de données, ou plusieurs équipes (Kubeflow). Si l'entreprise utilise déjà Azure, Azure ML devient plus pratique.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

La CI publie l'image sur ghcr.io à chaque tag `v*`, et le PC de déploiement la télécharge avec `docker compose up -d`, le modèle venant de l'artefact du même run. Pour revenir en arrière, on remet l'ancien tag dans `MAINTAI_IMAGE` (fichier `.env`) et on relance `docker compose up -d`.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, que le code s'installe, que le style est correct, que le modèle s'entraîne, que les tests passent et que l'image se construit. Elle ne vérifie pas que le modèle est bon avec les vrais relevés des machines, ni que l'appli marche chez l'utilisateur, ni ce que les tests ne couvrent pas.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Pour ne publier que des versions choisies, testées et numérotées. Sinon, le registre se remplirait de versions intermédiaires et il serait difficile de savoir laquelle déployer ou à laquelle revenir.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   GitHub crée un jeton temporaire (`GITHUB_TOKEN`) à chaque run et le met à disposition automatiquement. Personne n'a besoin de l'écrire, donc il ne peut pas fuiter dans le dépôt.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le niveau 3 : la surveillance de la dérive des données. `/health` dit seulement que le service tourne, alors que la dérive montre que les relevés reçus ne ressemblent plus à ceux de l'entraînement.

## 8. Le rendu Git

- Lien de la pull request : (à coller)
- La CI est verte sur la pull request : oui
- Le tag `tp7` existe sur GitHub : (oui / non, à compléter après `git push --tags`)
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non

## 9. Ce qui reste flou

Au début, l'utilisation de GitHub : cloner, créer une branche, faire une pull request et poser un tag.