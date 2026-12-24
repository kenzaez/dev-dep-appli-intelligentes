# ADR 009 : le seuil par le cout

Date : 24/12/2026 11:55 · Auteurs : Aymane Ameur El idrissi

## Contexte
Le seuil 0,30 utilise depuis le debut n'a jamais ete justifie. Une panne ratee coute 10 000 DH et une fausse alerte 1 500 DH, donc les deux erreurs n'ont pas le meme poids et il faut choisir le seuil avec ces couts.

## Options étudiées
Mesures sur les 1 000 releves de test (136 pannes) :

1. Seuil 0,30 (avant) : 164 alertes, 34 pannes ratees, rappel 0,750, precision 0,622, cout 433 000 DH. Peu de fausses alertes mais une panne sur quatre est ratee.
2. Seuil 0,35 (meilleur F1, 0,683) : 151 alertes, 38 pannes ratees, rappel 0,721, precision 0,649, cout 459 500 DH. Le F1 ne tient pas compte des couts.
3. Seuil 0,15 (le moins cher) : 238 alertes, 17 pannes ratees, rappel 0,875, precision 0,500, cout 348 500 DH. Plus de fausses alertes (119 au lieu de 62).

## Décision
On prend 0,15 car c'est le seuil le moins cher, 84 500 DH de moins que 0,30 pour 1 000 releves. Il est proche du seuil theorique 1 500 / (10 000 + 1 500) = 0,130.

## Conséquences
L'atelier recoit 238 alertes au lieu de 164 pour 1 000 releves, et une sur deux est fausse, donc il faut avoir le temps de faire ces inspections. Les pannes ratees passent de 34 a 17, il en reste donc encore. Si les couts ou les donnees changent, il faut relancer `python -m maintai.evaluation` et refaire le choix. Le seuil a ete choisi sur le jeu de test, il faudrait le verifier sur de nouvelles donnees.
