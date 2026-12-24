# ADR 009 : le seuil d'alerte choisi par le coût

Date : 24/12/2026 · Auteurs : Kenza Ezzahed (groupe à compléter)

## Contexte
L'atelier subit trop de pannes imprévues. Le seuil 0,3 avait été choisi à l'œil (ADR 004), sans dire ce que
coûtent les erreurs. Or elles n'ont pas le même prix : une panne ratée coûte 10 000 DH, une fausse alerte 1 500 DH.

## Options étudiées
Mesures sur le jeu de test (1 000 relevés, 136 pannes), avec `python -m maintai.evaluation` :

| Option | Seuil | Alertes | Fausses alertes | Pannes ratées | Rappel | Précision | Coût (DH) |
|---|---|---|---|---|---|---|---|
| 1. Garder le seuil actuel | 0,30 | 164 | 62 | 34 | 0,750 | 0,622 | 433 000 |
| 2. Le meilleur F1 | 0,35 | 151 | 53 | 38 | 0,721 | 0,649 | 459 500 |
| 3. Le moins cher | 0,15 | 238 | 119 | 17 | 0,875 | 0,500 | 348 500 |

1. Seuil 0,30 : rien à changer et moins de fausses alertes, mais une panne sur quatre est ratée.
2. Meilleur F1 : le meilleur équilibre entre rappel et précision, mais le F1 ignore les prix des deux erreurs.
3. Le moins cher : deux fois moins de pannes ratées, mais une alerte sur deux est fausse.

Pour comparer, ne jamais alerter coûterait 1 360 000 DH (136 pannes ratées).

## Décision
Le seuil **0,15**, valeur par défaut de `MAINTAI_THRESHOLD` dans `maintai/config.py` : c'est le moins cher des
19 seuils testés (de 0,05 à 0,95). Il coûte 84 500 DH de moins que 0,30 pour 1 000 relevés (−20 %).

Deux vérifications :
- le seuil théorique est 1 500 / (1 500 + 10 000) = 0,130, proche de 0,15 ;
- une validation croisée sur les seules données d'entraînement (4 000 relevés) donne aussi 0,15 : le choix ne
  dépend pas du jeu de test.

## Conséquences
- Pour 1 000 relevés, l'atelier reçoit 238 alertes au lieu de 164, dont 119 fausses au lieu de 62.
- Il rate encore 17 pannes au lieu de 34 : le modèle ne remplace pas la maintenance préventive.
- L'exactitude baisse de 0,904 à 0,864, autant que « jamais de panne » : elle ne doit plus servir à juger le modèle.
- Le risque à surveiller est la lassitude : si les équipes ignorent les alertes, le gain disparaît.
- Le seuil dépend des coûts. Avec une panne à 5 000 DH, ou une fausse alerte à 3 000 DH, le moins cher devient 0,20 ;
  avec une panne à 20 000 DH, 0,05. À recalculer si les coûts, les données ou le modèle changent.
- Le coût est plat autour du minimum (329 000 DH à 0,14, 352 500 DH à 0,16) : inutile de chercher une troisième décimale.
