# ADR 009 : seuil du suivi relevé à 0,20
**Statut :** acceptée ; remplace le seuil de 0,15 au suivi de l'[ADR 005](005-seuil-et-taille-des-morceaux.md). Depuis l'[ADR 010](010-alerte-en-deux-temps.md), ce seuil donne le niveau « à surveiller »

**Contexte.** Au seuil le moins cher sur la validation (0,15), 85 % des alertes étaient fausses sur le test. Nous visons 40 % d'alertes justes et 60 % des retards trouvés (CA-01).

**Options.** 1) Garder 0,15. 2) Passer à 0,20. 3) Viser plus haut (0,25 et plus) : moins de 60 % des retards trouvés sur le passé.

**Décision.** Option 2, choisie sur cinq périodes passées, sans le test (`python -m deliverywatch.backtest`), 7 jours avant la date promise :

| Période (début) | Alertes justes | Retards trouvés |
|---|---|---|
| 01/11/2017 | 46 % | 45 % |
| 15/12/2017 | 39 % | 69 % |
| 01/02/2018 | 54 % | 67 % |
| 15/03/2018 | 40 % | 79 % |
| 01/05/2018 | 31 % | 78 % |
| **Moyenne** | **42 %** | **68 %** |

Le seuil est fixé dans `SEUILS_FIXES` (`deliverywatch/config.py`), donc un réentraînement le garde. Le modèle lui-même ne change pas.

**Conséquences.**
- Sur le test : 17 % d'alertes justes au lieu de 15 %, 77 % des retards trouvés au lieu de 84 %. **CA-01 n'est toujours pas atteint** : les retards y sont plus rares (11 % des commandes suivies, contre 21 à 42 % sur le passé).
- Alertes du 1er août 2018 : 858 au lieu de 1 122.
- **Ce choix s'écarte des coûts 8 et 1.** Sur les périodes passées, 0,20 coûte 17 406, contre 10 190 au seuil théorique de 0,11. Sur le test, il coûte un peu moins que 0,15 (3 461 contre 3 685).
- Avec un seuil fixé, changer `DW_COUT_RETARD` ou `DW_COUT_ALERTE` ne déplace plus le seuil du suivi. Si les coûts réels sont proches de 8 et 1, il faut revenir à un seuil plus bas.
