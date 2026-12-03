# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G1  ·  **Membres :** EZZAHED KENZA  ·  **Date :** 3/12/2026

**Dépôt de travail (code complet, CI, tags, image) :** https://github.com/kenzaez/MLops_s7
**Image publiée :** ghcr.io/kenzaez/maintai (tags `v0.5.0`, `v0.5.1`)

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la racine du dépôt (et non dans `TP/TP7/.github/`), car GitHub ne lit les workflows qu'à cet endroit.

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :
```yaml
name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: tp

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: tp/requirements.txt
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
      - uses: actions/upload-artifact@v6
        with:
          name: maintai-modele
          path: |
            tp/models/
            tp/data/sensors.csv

  image:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/kenzaez/MLops_s7/actions/runs/47086288295 |
| durée | environ 1 min 15 s (job test) |
| étape en échec | `Run python -m pytest` (installation, ruff, données et entraînement sont verts) |
| étapes et job « skipped » | l'étape `actions/upload-artifact@v6` (le modèle n'est pas publié), et tout le job `image` (il dépend de `test` par `needs: test`, donc pas de `docker build`) |
| tests en échec (journal de l'étape rouge) | 5 failed, 45 passed, tous dans `tests/test_monitoring.py` : `test_each_request_is_logged_with_its_status_and_duration`, `test_stats_count_requests_and_server_errors`, `test_each_prediction_is_written_to_the_log`, `test_hotter_machines_drift_on_temperature_only`, `test_drift_command_exit_code` (le code du sprint 2 n'est pas encore écrit) |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions reste vide : aucun run ne démarre. GitHub ne lit les workflows que dans `.github/workflows/` à la racine du dépôt ; un dossier `.github` placé dans un sous-dossier est un dossier ordinaire, ignoré. Le test `test_ci.py` le signale d'ailleurs en local (10 failed au lieu de 8).

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Un run rouge prouve que le code de la branche casse quelque chose (style, entraînement ou tests). Le fusionner mettrait ce code cassé dans `main`, qui doit toujours passer les tests : toute l'équipe repartirait d'une base cassée, et un tag `v*` posé ensuite publierait une image non testée. Il faut d'abord corriger sur la branche, jusqu'à ce que le run soit vert.
## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-03 11:14:37,819 INFO POST /v1/predict 200 57.4 ms
api-1  | 2026-12-03 11:14:37,882 INFO POST /v1/predict 200 57.8 ms
api-1  | 2026-12-03 11:14:49,327 INFO GET /stats 200 7.5 ms
```

Réponse de `GET /stats` après vos essais :

```
{"requests":101,"errors":0,"mean_latency_ms":57.2,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | 50 relevés : temperature_c 0.02 ok, vibration_mm_s 0.06 ok, load_pct 0.02 ok, runtime_hours 0.12 ok — Pas de dérive | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | 100 relevés : **temperature_c 0.76 DÉRIVE**, vibration_mm_s 0.03 ok, load_pct 0.04 ok, runtime_hours 0.13 ok | 1 |

Le run de la pull request après le sprint 2 : lien, durée, résultat.

https://github.com/kenzaez/MLops_s7/actions/runs/47090597431 · 2 min 32 s · vert : 50 passed, image Docker construite (publication ignorée : pas de tag)

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
Image publiée : ghcr.io/kenzaez/maintai:v0.5.0
```

Sur le PC de déploiement (prénom du membre : Kenza), sortie de `docker compose ps` :

```
NAME                 IMAGE                            SERVICE   STATUS         PORTS
maintai-prod-api-1   ghcr.io/kenzaez/maintai:v0.5.0   api       Up 12 seconds  0.0.0.0:8000->8000/tcp
maintai-prod-ui-1    ghcr.io/kenzaez/maintai:v0.5.0   ui        Up 11 seconds  0.0.0.0:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.17.41:8000/health` | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit | `http://192.168.17.41:8501` | page Streamlit affichée (HTTP 200) |
| `simulate --url ... --hotter 15` | `http://192.168.17.41:8000` | 50 relevés envoyés : 16 alertes |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.48   DÉRIVE
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

`drift` compare la moyenne de **tous** les relevés du journal `logs/predictions.jsonl`. Au sprint 2, le journal de notre PC contenait 50 relevés normaux puis 50 relevés à +15 °C : la moyenne n'était décalée que d'environ 7,5 °C (≈ 0,75 écart-type). Sur le PC de déploiement, le journal est neuf et ne contient que les 50 relevés chauds : la moyenne est décalée de 15 °C (≈ 1,5 écart-type, σ = 10 °C).

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/kenzaez/maintai:v0.5.0` | 0.5.0 | premier lancement |
| version 2 | `ghcr.io/kenzaez/maintai:v0.5.1` | 0.5.1 | 160 s (téléchargement de l'image compris) |
| retour arrière | `ghcr.io/kenzaez/maintai:v0.5.0` | 0.5.0 | 23 s (image déjà présente) |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut : Docker Desktop, le dossier `deploy` (`compose.yaml`, `.env` écrit à la main avec `MAINTAI_IMAGE` et la clé API), et l'artefact `maintai-modele` dézippé (`models/` et `data/`) à côté de `compose.yaml`. Il n'y a **pas** : Python, le code source, Git, les tests, ni de `docker build` : l'image est téléchargée depuis ghcr.io.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

Une page au plus. Complétez le tableau avec la démonstration et vos lectures.

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Nos PC + runners GitHub ; un PC avec Docker en production | Sur un cluster Kubernetes (sur site ou dans n'importe quel cloud) | Dans le cloud Microsoft Azure (espace de travail Azure ML) |
| Ce qu'il faut installer ou payer | Gratuit : Python, Docker Desktop, compte GitHub (Actions et ghcr.io gratuits pour un dépôt public) | Open source, mais il faut un cluster Kubernetes et l'équipe pour l'administrer (le coût est surtout humain et machines) | Abonnement Azure : paiement à l'usage des calculs, du stockage et des points de terminaison ; rien à administrer |
| Suivi des expériences | MLflow (local, `mlflow.db`), DVC pour les versions des données | Kubeflow Pipelines garde les runs et artefacts ; souvent couplé à MLflow ou à Katib pour les hyperparamètres | Intégré (jobs, métriques, registre de modèles), compatible avec l'API MLflow |
| Pipeline d'entraînement planifié | Pas vraiment : `python -m maintai.train` à la main ou dans la CI ; on pourrait ajouter un `schedule:` (cron) dans GitHub Actions | Oui : pipelines (DAG de conteneurs) planifiables, récurrents, distribués sur le cluster | Oui : pipelines Azure ML et planifications, sur des clusters de calcul qui s'allument à la demande |
| Mise en service du modèle | Image Docker (FastAPI) publiée par la CI, `docker compose` sur un PC ; version = une ligne de `.env` | KServe : service de prédiction sur Kubernetes, mise à l'échelle automatique, déploiement canari | Points de terminaison gérés (en ligne ou par lots), mise à l'échelle et répartition du trafic entre versions |
| Surveillance | Fait maison : journal des requêtes, `/stats`, `predictions.jsonl` + `python -m maintai.drift` à lancer à la main | Prometheus / Grafana du cluster ; la dérive reste à ajouter (outils tiers) | Azure Monitor / Application Insights, surveillance de modèle et de dérive des données intégrée |
| Quand ça vaut la complexité | Une petite équipe, un ou quelques modèles, un seul site, peu de trafic | Plusieurs équipes et beaucoup de modèles, déjà un Kubernetes, besoin de rester indépendant d'un cloud | Une entreprise déjà sur Azure, qui veut du géré, de la sécurité et de la conformité sans administrer d'infrastructure |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Aujourd'hui, notre chaîne (MLflow, DVC, Docker, GitHub Actions) : un seul modèle, un seul site, une petite équipe ; elle est gratuite, nous la comprenons de bout en bout, et elle remplit les trois garanties du chef de projet. Nous changerions d'avis si MaintAI devait servir beaucoup d'usines ou de machines (trafic, plusieurs instances, haute disponibilité), réentraîner régulièrement plusieurs modèles, ou si l'entreprise imposait son cloud : Azure ML si elle est déjà chez Microsoft et veut du géré, Kubeflow si elle a déjà un cluster Kubernetes et une équipe pour l'exploiter.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

Un tag `v*` fait construire et publier l'image sur ghcr.io par la CI, seulement après des tests verts ; le PC de déploiement la télécharge avec `docker compose up -d`, et le modèle arrive par l'artefact `maintai-modele` du même run, dézippé à côté de `compose.yaml`. Pour revenir en arrière, on remet l'ancien tag dans `MAINTAI_IMAGE` du `.env` et on relance `docker compose up -d` : moins d'une minute, sans rebuild.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, que le projet s'installe, respecte le style (ruff), produit données et modèle, passe tous les tests et que l'image Docker se construit. Elle ne vérifie pas ce que les tests ne couvrent pas : la qualité réelle du modèle sur de vraies données, le comportement en production (réseau, pare-feu, `.env`, modèle bien monté), la dérive des données, ni la charge.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Un tag désigne une version figée, choisie volontairement et nommée (`v0.5.0`) : c'est ce nom qu'on met dans `.env` et qui permet le retour arrière. Publier à chaque push remplirait le registre d'images intermédiaires sans nom stable, et la production pourrait prendre une version non validée.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   De `secrets.GITHUB_TOKEN` : un jeton temporaire que GitHub crée automatiquement pour chaque run, avec les droits donnés par `permissions:` (ici `packages: write`), et qui expire à la fin du run. Il n'est jamais écrit dans le dépôt et il est masqué dans les journaux.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le troisième, la surveillance du modèle : `predictions.jsonl` et `python -m maintai.drift` montrent que les entrées ne ressemblent plus aux données d'entraînement. `/health` (le service) et le journal / `/stats` (les requêtes) voient un code 200 rapide et ne savent rien de la justesse des prédictions ; pour la vérifier vraiment, il faudrait en plus les vraies pannes observées.

## 8. Le rendu Git

- Lien de la pull request : branche `tp7` → `main`, https://github.com/kenzaez/dev-dep-appli-intelligentes/pulls
- La CI est verte sur la pull request : oui, sur le dépôt de travail MLops_s7 (https://github.com/kenzaez/MLops_s7/actions/runs/47090597431 : 50 passed) ; les tags `v0.5.0` et `v0.5.1` y ont publié l'image sur ghcr.io
- Le tag `tp7` existe sur GitHub : non, il sera posé après la fusion de la pull request
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (ils sont ignorés par `.gitignore`)

## 9. Ce qui reste flou

- Comment automatiser le passage du modèle vers le PC de déploiement (aujourd'hui l'artefact est téléchargé et dézippé à la main, et il expire).
- Quand et comment réentraîner le modèle après une dérive détectée, sans intervention manuelle.
