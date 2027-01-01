# ADR 005 : seuil par le coût, morceaux de 80 mots
**Statut :** acceptée ; les coûts restent à valider avec un vrai responsable

## Seuil
**Contexte.** Un retard manqué coûte plus cher qu'une fausse alerte. Nous supposons 8 contre 1.

**Décision.** Prendre le seuil le moins cher sur la validation : 0,24 le jour de la commande (modèle retiré depuis, [ADR 011](011-retrait-du-jour-de-la-commande.md)), 0,15 au suivi (relevé ensuite à 0,20, voir l'[ADR 009](009-seuil-du-suivi.md)). Le seuil théorique est 0,11.
Les coûts se changent avec `DW_COUT_RETARD` et `DW_COUT_ALERTE`, puis un réentraînement.

**Conséquences.** Beaucoup de fausses alertes, acceptées parce qu'elles coûtent peu. Si l'équipe ne peut pas toutes les traiter, elle suit l'ordre de la liste.

## Taille des morceaux
Mesuré sur 15 questions :

| Mots par morceau | Chevauchement | Morceaux | hit@1 | hit@3 |
|---|---|---|---|---|
| 40 | 10 | 31 | 0,73 | 1,00 |
| **80** | **20** | **16** | **0,80** | **1,00** |
| 150 | 30 | 12 | 0,80 | 1,00 |

**Décision.** 80 mots : aussi bon que 150, avec moins de texte à lire pour le LLM, donc plus rapide.

**Conséquences.** Le hit@3 est parfait partout : nos documents sont trop peu nombreux pour bien départager les tailles.
