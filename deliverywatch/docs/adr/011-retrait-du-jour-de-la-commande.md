# ADR 011 : ne plus prédire le jour de la commande
**Statut :** acceptée ; modifie l'exigence EF-01 du cahier des charges (version 0.5)

**Contexte.** Le cahier des charges demandait un premier score le jour de la commande. Nous l'avons construit et mesuré, avec un modèle LightGBM à part. Ce jour-là, le colis n'est pas parti et on sait trop peu de choses.
Résultats sur le test (14 485 commandes, 620 retards) :

| Méthode | Rappel | Précision | PR AUC | Coût |
|---|---|---|---|---|
| LightGBM | 0,213 | 0,075 | 0,061 | 5 538 |
| Régression logistique | 0,174 | 0,097 | 0,075 | 5 101 |
| Ne jamais alerter | 0 | 0 | 0,043 | 4 960 |

Il ne respectait ni CA-01, ni CA-02, ni CA-03.

**Options.** 1) Le garder, sans jamais déclencher d'alerte. 2) Le remplacer par la régression logistique : elle coûte aussi plus cher que de ne rien faire. 3) Le retirer.

**Décision.** Option 3. Un score plus mauvais que « ne rien faire » n'aide pas le responsable. L'application garde un seul modèle, le suivi quotidien.

**Conséquences.**
- **Cette décision a été prise après avoir vu les résultats du test.** Les critères sont maintenant mesurés sur le suivi seul : CA-02 et CA-03 passent parce que la partie qui échouait a été retirée, pas parce que le modèle est meilleur.
- `date_du_jour` devient obligatoire dans l'API : sans elle, la réponse est 422.
- Un seul modèle à entraîner, à expliquer et à surveiller.
- À revoir si de nouvelles données, comme le transporteur choisi, sont connues dès la commande.
