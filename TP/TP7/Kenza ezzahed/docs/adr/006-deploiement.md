# ADR 006 : Déployer MaintAI par une image publiée sur ghcr.io et un modèle livré comme artefact de la CI

Date : 03/12/2026 · Auteurs : EZZAHED Kenza

## Contexte
Le chef de projet exige que la version en service soit une version testée, et qu'on puisse revenir à la précédente en une minute. Jusqu'au TP6, l'image Docker n'existait que sur le PC qui l'avait construite, et rien ne garantissait que les tests avaient tourné avant.

## Options étudiées
1. **Construire l'image sur le PC de déploiement** (`git clone` puis `docker compose up --build`) : simple, aucun registre. Mais il faut Git, le code source et plusieurs minutes de build ; rien ne prouve que le code construit a passé les tests ; revenir en arrière demande un `git checkout` et un nouveau build.
2. **Image publiée par la CI sur ghcr.io pour chaque tag `v*`, modèle téléchargé depuis l'artefact du même run** : la CI ne publie qu'après le job `test` vert ; le PC de déploiement n'a besoin que de Docker, d'un `compose.yaml` et d'un `.env`. Il faut un registre (gratuit sur GitHub pour un paquet public) et une étape manuelle pour le modèle.
3. **Modèle copié dans l'image** : un seul objet à livrer, mais chaque réentraînement oblige à republier l'image, et l'image grossit ; on mélange le cycle de vie du code et celui du modèle.

## Décision
Option 2. Un tag `v*` sur `main` déclenche le run : tests, puis `docker build` et `docker push ghcr.io/<compte>/maintai:<tag>` (authentification par le `GITHUB_TOKEN` du run, aucun mot de passe écrit). Le modèle (`models/`) et `data/sensors.csv` produits par ce même run sont téléchargés comme artefact `maintai-modele` et dézippés à côté de `deploy/compose.yaml`, monté en lecture seule. La version en service est une seule ligne : `MAINTAI_IMAGE` dans le `.env`.

**Retour arrière :** remettre l'ancien tag dans `MAINTAI_IMAGE` (par ex. `...:v0.5.0`), puis `docker compose up -d` : Docker réutilise l'image déjà présente localement, le conteneur est recréé en quelques secondes.

## Conséquences
- Facilite : une version en service est toujours une version testée et identifiée par un tag ; le PC de déploiement n'a ni Python ni code source ; le retour arrière prend moins d'une minute.
- Coûte : le paquet ghcr.io doit être rendu public (ou il faut un `docker login` sur le PC de déploiement) ; le modèle est copié à la main depuis l'artefact, qui expire (90 jours par défaut) et n'est pas versionné avec le tag ; le `.env` (clé API) est écrit à la main sur chaque machine.
- À surveiller : que le modèle déployé corresponde bien à l'image (même run) ; `GET /health` (`model_loaded`) après chaque changement ; `python -m maintai.drift` dans le conteneur pour la dérive des données ; les tags ne doivent jamais être déplacés (une image `v0.5.0` = un seul contenu).
