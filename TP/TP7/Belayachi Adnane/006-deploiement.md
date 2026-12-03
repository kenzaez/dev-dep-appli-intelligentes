# ADR 006 : déployer MaintAI par image publiée et retour arrière par tag

Date : 03/12/2026 · Auteurs : [Belayachi Adnane]

## Contexte
Le chef de projet veut que la version en service soit une version testée, et qu'on puisse la remplacer par la précédente en une minute. Jusqu'au TP6, l'image n'existait que sur le PC qui l'avait construite.

## Options étudiées
1. **Construire l'image sur le PC de déploiement** (`docker compose up --build`) : simple, mais il faut le code source, Git et un accès réseau pour pip, et rien ne garantit que l'image est celle qui a passé les tests.
2. **Copier l'image à la main** (`docker save` / `docker load`) : ne demande pas de registre, mais le transfert est manuel et le suivi des versions se fait par nom de fichier.
3. **Publier l'image sur ghcr.io depuis la CI, pour chaque tag `v*`** : l'image publiée est celle que la CI vient de tester ; le PC de déploiement n'a besoin que de Docker.

## Décision
Option 3. Un tag `v*` déclenche la publication de `ghcr.io/belayach1/maintai:<tag>` après le job `test`. Le PC de déploiement reçoit un `compose.yaml`, un `.env` écrit à la main (`MAINTAI_IMAGE`, `MAINTAI_API_KEY`) et l'artefact `maintai-modele` (`models/`, `data/`) produit par le même run. Pour revenir en arrière, on remet l'ancien tag dans `MAINTAI_IMAGE` puis `docker compose up -d` : environ 2 secondes sur notre PC, puisque l'ancienne image est déjà en local.

## Conséquences
- La version qui tourne tient en une ligne du `.env`, et chaque version est reproductible à partir de son tag.
- Le paquet doit être public pour être téléchargé sans identifiants, et le tag doit être posé sur le bon commit : un tag posé avant la fusion publie l'ancien code.
- Le modèle est livré à part de l'image : il faut l'artefact du même run, sinon l'image et le modèle peuvent ne pas correspondre.
- La surveillance reste manuelle (`/stats`, `docker compose logs api`, `python -m maintai.drift`) : rien ne prévient quand une dérive apparaît.
