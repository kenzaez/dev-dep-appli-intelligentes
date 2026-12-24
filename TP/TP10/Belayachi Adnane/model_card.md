# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 24/12/2026 · Équipe : G1, Belayachi Adnane

## Ce que fait le modèle
Le modele recoit un releve de 4 capteurs d'une machine et rend une probabilite de panne entre 0 et 1, avec une alerte si elle atteint le seuil. C'est une regression logistique sur des variables standardisees (scikit-learn). Il ne decide rien : c'est le chef d'equipe ou le technicien qui decide d'aller inspecter la machine.

## Données
Les donnees sont synthetiques, generees par `python -m maintai.dataset` (graine 42) : 5 000 releves, dont 13,6 % de pannes.

- `temperature_c` : temperature du moteur (°C)
- `vibration_mm_s` : vitesse de vibration (mm/s)
- `load_pct` : charge (% de la capacite nominale)
- `runtime_hours` : heures de fonctionnement cumulees (h)

La cible est `failure` (1 = panne, 0 = pas de panne). Decoupage stratifie : 4 000 releves pour l'entrainement et 1 000 pour le test, avec la meme proportion de pannes.

## Performances
Sur les 1 000 releves de test (136 pannes), au seuil 0,15 :

| | Modele | Jamais de panne |
|---|---|---|
| rappel | 0,875 | 0 |
| precision | 0,500 | 0 |
| F1 | 0,636 | 0 |
| exactitude | 0,864 | 0,864 |

L'exactitude est la meme, mais le modele voit 119 pannes sur 136 et l'autre methode aucune.

## Seuil d'alerte
Seuil utilisé : 0,15

Il a ete choisi par le cout (ADR 009) : une panne ratee coute 10 000 DH et une fausse alerte 1 500 DH. Il coute 348 500 DH pour 1 000 releves, contre 433 000 DH avec l'ancien seuil 0,30. Le seuil a ete choisi sur le jeu de test, donc ce cout est peut-etre un peu optimiste.

## Ce qui compte pour le modèle
Coefficients : `vibration_mm_s` (2,164), `temperature_c` (1,370), `load_pct` (1,248), `runtime_hours` (0,718). L'importance par permutation donne le meme ordre (0,519, 0,171, 0,162, 0,055). Pour une alerte, `/v1/explain` montre combien chaque variable a ajoute ou enleve au logit, donc quoi verifier en premier sur la machine.

## Limites
- Les donnees sont synthetiques : les performances sur de vraies machines ne sont pas connues.
- Il manque des variables utiles : type de machine, age des pieces, derniere maintenance, historique des pannes.
- En dehors des plages d'entrainement (par exemple plus de 20 000 h), le modele repond quand meme mais il extrapole.
- Une alerte sur deux est fausse et 17 pannes sur 136 sont encore ratees.
- Le modele regarde un seul releve, pas l'evolution dans le temps.

## Usage prévu
Il sert a choisir quelles machines inspecter en premier, dans le cadre du cours. Il ne doit pas servir a arreter une machine automatiquement, a remplacer les procedures de securite ou la maintenance prevue, ni a juger le travail d'un technicien.
