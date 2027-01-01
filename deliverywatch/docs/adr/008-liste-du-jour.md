# ADR 008 : montrer d'abord les 50 commandes les plus risquées
**Statut :** acceptée ; la taille 50 reste à valider avec un vrai responsable

**Contexte.** Au seuil le moins cher, 1 122 commandes sur 2 068 sont en alerte le 1er août 2018. Une équipe ne peut pas toutes les traiter.

**Options.** 1) Garder toutes les alertes. 2) Monter le seuil. 3) Montrer une liste courte chaque jour. 4) Ajouter des variables (file d'attente du vendeur,
durée du trajet, jours ouvrés).

**Décision.** Option 3 : les 50 commandes les plus risquées, à au moins 3 jours de la date promise pour avoir le temps d'agir. C'est la vue par défaut ;
toutes les alertes restent accessibles. Mesuré sur cinq périodes passées, sans le test (`python -m deliverywatch.backtest`) :

| Période (début) | Alertes justes | Retards trouvés | Nouvelles commandes par jour |
|---|---|---|---|
| 01/11/2017 | 44 % | 23 % | 15,5 |
| 15/12/2017 | 53 % | 33 % | 16,8 |
| 01/02/2018 | 57 % | 21 % | 18,0 |
| 15/03/2018 | 67 % | 30 % | 19,4 |
| 01/05/2018 | 38 % | 47 % | 16,7 |
| **Moyenne** | **52 %** | **31 %** | **17,3** |

Chaque commande compte une seule fois. L'option 4 a été essayée : 56 % d'alertes justes au lieu de 52 %, et toujours 31 % de retards trouvés. Le gain est trop petit pour
compliquer les données et l'API.

**Conséquences.** Les alertes sont plus souvent justes, mais la liste manque environ 7 retards sur 10. Une liste plus longue en trouverait plus, avec plus de fausses alertes.
Quand les retards sont rares, la précision baisse. Le seuil d'alerte ne change pas ici ; il a été relevé ensuite (voir l'[ADR 009](009-seuil-du-suivi.md)).
