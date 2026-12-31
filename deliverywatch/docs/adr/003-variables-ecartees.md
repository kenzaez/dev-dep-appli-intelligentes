# ADR 003 : écarter le mois et les taux de retard récents
**Statut :** acceptée ; la colonne `validation` décrit un modèle retiré depuis ([ADR 011](011-retrait-du-jour-de-la-commande.md))

**Contexte.** La première version utilisait aussi le mois, le taux de retard du trajet et le taux de retard récent. Sur le test, elle était mauvaise :
le jour de la commande, elle coûtait plus cher que de ne jamais alerter.

**Cause probable.** Le modèle apprenait l'époque (un très mauvais mois de mars 2018), pas la commande. Ces variables changent de sens d'un mois à l'autre.

**Décision.** Ne pas régler sur le test. Rejouer cinq périodes du passé (`python -m deliverywatch.backtest`) et garder ce qui y est le moins cher.
Coût total sur les cinq périodes :

| Variables | `validation` | `suivi` |
|---|---|---|
| Toutes | 36 053 | 11 418 |
| **Sans les trois** | **32 949** | **10 190** |
| Ne jamais alerter | 38 184 | 38 184 |
| Toujours alerter | 46 320 | 9 560 |

**Conséquences.** Le modèle est plus stable. Mais au suivi, « toujours alerter » coûte un peu moins sur ces cinq périodes, où les retards étaient fréquents :
avec un rapport de coût de 8, alerter tout le monde est rentable dès 11 % de retards. Le modèle garde l'intérêt de **trier**.
