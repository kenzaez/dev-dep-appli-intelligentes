# ADR 010 : une alerte en deux temps
**Statut :** acceptée ; complète l'[ADR 009](009-seuil-du-suivi.md)

**Contexte.** Sept jours avant la date promise, 83 % des alertes sont fausses sur le test. Plus la date approche, plus la prédiction est juste, mais moins il reste de temps pour agir.

**Options.** 1) Garder une seule alerte dès J-7. 2) Alerter seulement à J-3. 3) Deux niveaux : « à surveiller », puis « alerte » dans les derniers jours.

**Décision.** Option 3.

| Niveau | Quand | Risque |
|---|---|---|
| À surveiller | Plus de 5 jours avant la date promise | 0,20 ou plus |
| Alerte | 5 jours avant ou moins | 0,29 ou plus |

Le jour et le seuil ont été choisis sur cinq périodes passées, avec une règle fixée d'avance : le jour le plus tôt, parmi J-7 à J-3, où **chaque** période atteint 40 % d'alertes justes et 60 % des retards trouvés,
puis le seuil dont la pire période a la meilleure précision. J-7 et J-6 ne passent pas ; J-5 est le premier (`python -m deliverywatch.backtest`) :

| Période (début) | Alertes justes | Retards trouvés |
|---|---|---|
| 01/11/2017 | 59 % | 60 % |
| 15/12/2017 | 50 % | 81 % |
| 01/02/2018 | 63 % | 75 % |
| 15/03/2018 | 51 % | 86 % |
| 01/05/2018 | 40 % | 86 % |
| **Moyenne** | **53 %** | **78 %** |

**Conséquences.**
- Sur le test, mesuré une fois avec ce choix : **25 % d'alertes justes** au lieu de 17 % à J-7, et 75 % des retards trouvés au lieu de 77 %. **La cible de 40 % n'est toujours pas atteinte** : à J-5, 17 % des commandes suivies du test sont en retard, contre 34 à 57 % sur le passé.
- Le 1er août 2018 : 153 alertes et 687 commandes à surveiller, au lieu de 858 alertes.
- Mesurée ensuite sur le test, l'alerte atteint la cible à J-2 (49 % d'alertes justes, 66 % des retards trouvés). Nous gardons J-5 pour laisser le temps d'agir (`python -m deliverywatch.courbe`).
- L'alerte arrive deux jours plus tard. Les commandes à surveiller restent visibles pour agir plus tôt.
- Les mesures sont prises le jour J-5. L'application recalcule le risque chaque jour ensuite : suivie chaque matin de J-5 au jour promis, l'alerte est juste dans 22 % des cas sur le test (mesuré après la décision).
- Pour aller plus loin, il faut le suivi du transporteur, absent d'Olist.
