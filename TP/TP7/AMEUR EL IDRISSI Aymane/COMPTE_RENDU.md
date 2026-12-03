# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G1  ·  **Membres :** AMEUR EL IDRISSI Aymane  ·  **Date :** 03/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP7.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

.github/workflows/ci.yml

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed, 4 warnings in 35.34s 
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
# Intégration continue de MaintAI (TP7).
# GitHub ne lit ce fichier qu'à la racine du dépôt : .github/workflows/ci.yml
# À chaque push sur main et à chaque pull request : lint, entraînement, tests, image Docker.
# À chaque tag v* (v0.5.0, v0.5.1...) : l'image est en plus publiée sur ghcr.io.

name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP              # le projet est dans ce dossier du dépôt

jobs:
  test:
    runs-on: ubuntu-latest             # une machine Linux neuve, prêtée par GitHub
    steps:
      - uses: actions/checkout@v5      # 1. récupérer le code du commit
      - uses: actions/setup-python@v6  # 2. installer Python, comme sur nos PC
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/requirements.txt
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: pytest
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            TP/models/
            TP/data/sensors.csv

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

Premier run du workflow (déclenché par un push sur `main`, pas par une pull request) :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) |https://github.com/4ymanee/MainAI/actions/runs/47081195699|
| durée |1m 33s|
| étape en échec |Run pytest|
| étapes et job « skipped » |Run actions/upload-artifact@v6 et Post Run actions/setup-python@v6|
| tests en échec (journal de l'étape rouge) |5 échecs, 45 réussites : `test_each_request_is_logged_with_its_status_and_duration` (StopIteration), `test_stats_count_requests_and_server_errors` (compteur inchangé), `test_each_prediction_is_written_to_the_log` (fichier absent), `test_hotter_machines_drift_on_temperature_only` (dérive non signalée), `test_drift_command_exit_code` (code 0 au lieu de 1).|

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

Le workflow n'apparaît pas et aucun run n'est déclenché : GitHub ne découvre les workflows que dans `.github/workflows/` à la racine du dépôt. Le projet peut être dans un sous-dossier (`TP`), mais le fichier du workflow, lui, doit rester à la racine.

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Parce que les contrôles obligatoires ont échoué : la branche introduirait alors un état que les tests n'acceptent pas. Ici, les cinq échecs identifiaient précisément les fonctions de surveillance manquantes ; fusionner aurait aussi laissé l'étape de création de l'artefact et le job de construction de l'image ignorés.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-03 11:59:50,636 INFO GET / 404 1.7 ms
api-1  | 2026-12-03 12:11:03,025 INFO GET /health 200 3.6 ms
api-1  | 2026-12-03 12:11:03,965 INFO GET /stats 200 3.1 ms
```

Réponse de `GET /stats` après vos essais (1 `/health` + 50 relevés normaux + 50 relevés plus chauds) :

```json
{"requests":101,"errors":0,"mean_latency_ms":9.7,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | `Pas de dérive.` (`temperature_c` : `0.02`, `vibration_mm_s` : `0.06`, `load_pct` : `0.02`, `runtime_hours` : `0.12`) | `0` |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | `Dérive sur : temperature_c` (`temperature_c` : `0.76` DÉRIVE ; autres variables `ok` : `0.03`, `0.04`, `0.13`) | `1` |

Dernier run du workflow après le sprint 2 (push sur `main`, pas une pull request) : [run #2](https://github.com/4ymanee/MainAI/actions/runs/47090870463), **2 min 45 s**, succès. `pytest` : **50 passed, 4 warnings** ; le build Docker a réussi et la publication a été ignorée car ce n'était pas un tag `v*`. Aucun run de pull request n'a été trouvé.

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/4ymanee/maintai:v0.5.1
```

Sur le PC de déploiement (prénom du membre : Aymane), sortie de `docker compose ps` :

```
NAME                   IMAGE                            COMMAND                  SERVICE   CREATED          STATUS          PORTS
maintai-modele-api-1   ghcr.io/4ymanee/maintai:v0.5.1   "uvicorn maintai.api…"   api       16 minutes ago   Up 16 minutes   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
maintai-modele-ui-1    ghcr.io/4ymanee/maintai:v0.5.1   "python -m streamlit…"   ui        16 minutes ago   Up 16 minutes   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://<IP>:8000/health` | Non testé depuis un autre PC (en local : `{"status":"ok","model_loaded":true}`) |
| l'interface Streamlit | `http://<IP>:8501` | Non testé depuis un autre PC (en local : HTTP `200`) |
| `simulate --url ... --hotter 15` | Non exécuté (seuls 50 relevés normaux ont été envoyés pour l'instant) | — |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement (après les 50 relevés normaux actuels ; relancer après `--hotter 15`) :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.02   ok
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Pas de dérive.
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Le journal `logs/predictions.jsonl` conserve tous les relevés envoyés depuis le démarrage du service. Au sprint 2, il contenait les 50 relevés normaux suivis des 50 relevés plus chauds : la moyenne globale n'augmentait donc que de la moitié de l'échauffement (+7,5 °C), ce qui réduit l'écart mesuré. Sur un PC de déploiement neuf n'ayant reçu que les relevés `--hotter 15`, la moyenne augmente de tout l'échauffement (+15 °C), produisant un écart environ deux fois plus grand.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/4ymanee/maintai:v0.5.1` | `0.5.0` (`__version__` non incrémenté dans `maintai/__init__.py`) | — |
| version 2 | Non exécutée | — | — |
| retour arrière | Non exécuté | — | — |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Docker avec Docker Compose, un fichier `.env` configuré (`MAINTAI_IMAGE` et clé API), le `compose.yaml` de déploiement et les dossiers `models/` et `data/` extraits de l'artefact CI sont nécessaires. Il faut aussi pouvoir tirer l'image depuis GHCR et ouvrir les ports utilisés (8000 et 8501). Python et le code source du projet ne sont pas nécessaires sur cette machine : l'image contient le code et les dépendances.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

Une page au plus. Complétez le tableau avec la démonstration et vos lectures.

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | En local ou sur un serveur Docker ; les vérifications CI tournent sur les runners GitHub Actions. | Sur un cluster Kubernetes à gérer, local ou dans le cloud. | Services managés sur Azure, avec calcul et stockage dans le compte Azure. |
| Ce qu'il faut installer ou payer | MLflow, DVC et Docker ; Actions et GHCR ont des quotas et limites de stockage/transfert selon le compte. | Cluster Kubernetes, stockage, réseau et composants Kubeflow ; coût d'infrastructure et d'exploitation significatif. | Ressources Azure ML, calcul, stockage et éventuels endpoints facturés selon l'usage et la région. |
| Suivi des expériences | MLflow suit paramètres, métriques, artefacts et versions ; DVC versionne les données. | Pipelines et métadonnées Kubeflow, avec composants d'expérimentation selon la configuration. | Jobs et expériences Azure ML, avec suivi des métriques, artefacts et modèles. |
| Pipeline d'entraînement planifié | Pas de planification d'entraînement dans cette chaîne ; Actions lance lint, tests et build sur push/PR, et publie sur tag. | Pipelines reproductibles et planifiables, avec dépendances entre étapes. | Pipelines Azure ML déclenchables ou planifiables, avec calcul managé. |
| Mise en service du modèle | Image Docker publiée, puis lancée avec Docker Compose ; modèle et données montés séparément. | Déploiement sur Kubernetes ; souvent complété par un outil de serving tel que KServe. | Endpoints managés en ligne ou batch, avec gestion de versions et mise à l'échelle. |
| Surveillance | Logs, `/stats` et analyse de dérive des entrées via `maintai.drift` ; intervention manuelle. | Observabilité à assembler sur le cluster (métriques, logs et surveillance du modèle selon les composants retenus). | Intégration avec Azure Monitor et outils de suivi des données/modèles, à configurer selon le scénario. |
| Quand ça vaut la complexité | Petite application et équipe réduite, quand une chaîne simple suffit. | Plusieurs équipes/services ML ayant besoin de pipelines Kubernetes personnalisés et contrôlés. | Besoin de services managés, de gouvernance, d'intégration Azure ou d'une mise à l'échelle sans administrer la plateforme ML soi-même. |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Je recommande la chaîne actuelle : elle est suffisante pour une application de démonstration et garde les coûts et l'exploitation bas. Je réévaluerais Kubeflow si plusieurs équipes avaient besoin de pipelines complexes et reproductibles sur Kubernetes ; je considérerais Azure ML si le besoin principal devenait le déploiement managé, la gouvernance ou l'intégration aux services Azure.

## 6. Décision : l'ADR 006

Le fichier `docs/adr/006-deploiement.md` n'est pas présent dans le dépôt consulté (seul le modèle `docs/adr/000-modele.md` existe). D'après `deploy/compose.yaml`, comment l'image et le modèle arrivent-ils sur le PC de déploiement, et comment revenir en arrière ? Résumé en deux phrases :

Docker Compose tire l'image versionnée depuis GHCR avec `MAINTAI_IMAGE`, tandis que le modèle et les données sont fournis séparément par l'artefact CI et montés en lecture seule. Pour revenir en arrière, remettre dans `.env` l'ancien tag de `MAINTAI_IMAGE`, puis relancer `docker compose up -d`.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie le lint, l'installation, la génération des données, l'entraînement, les tests et la construction de l'image. Elle ne prouve pas que le service fonctionne sur la machine de production, que les ports et secrets y sont bien configurés, ni que les prédictions correspondent à la réalité sur des données de terrain.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Un tag `v*` identifie une version destinée à être publiée et déployée ; publier chaque push produirait des images de développement non validées comme versions stables. Les push et PR vérifient quand même que l'image se construit.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   GitHub fournit automatiquement le secret temporaire `${{ secrets.GITHUB_TOKEN }}` pour le run. Le workflow l'utilise pour se connecter à GHCR, avec la permission `packages: write`, et l'envoie à `docker login` via l'entrée standard plutôt que de l'écrire en clair dans le dépôt.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le troisième niveau, la surveillance du modèle par dérive des entrées, peut signaler que les relevés reçus s'écartent des données d'entraînement. Ce signal ne prouve toutefois pas que les prédictions sont fausses ; pour le vérifier, il faut comparer les prédictions aux résultats réels (étiquettes) une fois disponibles.

## 8. Le rendu Git

- Lien de la pull request : 
- La CI est verte sur la pull request : Le run réussi vérifié est un push sur `main`.
- Le tag `tp7` existe sur GitHub : 
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non ; le statut du dépôt était propre et ces chemins sont ignorés par `.gitignore`.

## 9. Ce qui reste flou
