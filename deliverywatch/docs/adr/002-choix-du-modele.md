# ADR 002 : deux modèles LightGBM
**Statut :** acceptée ; le modèle du jour de la commande (`validation`) a été retiré ensuite ([ADR 011](011-retrait-du-jour-de-la-commande.md))

**Contexte.** On décide à deux moments : le jour de la commande, puis chaque jour. Au suivi, on sait si le colis est parti.

**Options.** Régression logistique, forêt aléatoire ou LightGBM ; un modèle unique ou un par moment.

**Décision.** Un modèle par moment, choisi par la PR AUC sur la **validation** :

| Modèle | PR AUC `validation` | PR AUC `suivi` | Coût `suivi` |
|---|---|---|---|
| Régression logistique | 0,100 | 0,397 | 2 066 |
| Forêt aléatoire | 0,097 | 0,379 | 1 901 |
| **LightGBM** | **0,127** | **0,409** | **1 879** |

LightGBM accepte aussi les valeurs manquantes et calcule lui-même des contributions SHAP exactes : la bibliothèque `shap` est inutile.
La forêt sert seulement de comparaison, car nous n'avons pas d'explication exacte pour elle.

**Conséquences.** Sur le test, la régression logistique coûtait un peu moins au suivi avec le seuil de 0,15 (3 479 contre 3 685 ; 3 461 depuis l'ADR 009) et a une meilleure PR AUC le jour de la commande (0,075 contre 0,061).
Nous gardons le choix fait sur la validation : changer après avoir vu le test serait tricher. À revoir avec de nouvelles données.
