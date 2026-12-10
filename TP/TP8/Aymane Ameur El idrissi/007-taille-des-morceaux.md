# ADR 007 : taille des morceaux pour la recherche dans les documents

Date : 10/12/2026 · Auteurs : Aymane Ameur El idrissi

## Contexte
Pour chercher dans corpus/ il faut couper les documents en morceaux, et la taille change ce que la recherche retrouve. En seance 11 le LLM va lire les morceaux trouves, donc il faut que le bon morceau contienne la reponse sans etre trop long pour qwen2.5:1.5b.

## Options étudiées
1. 30 mots, chevauchement 10 : 118 morceaux, index en 26 s, hit@1 = 0.53, hit@3 = 0.80. Morceaux precis mais la reponse est souvent coupee (vidange de la presse, pression des prises d'air).
2. 60 mots, chevauchement 15 : 55 morceaux, index en 20 s, hit@1 = 0.53, hit@3 = 0.87. Rate encore la vidange car le morceau s'arrete juste avant "4 000 heures".
3. 150 mots, chevauchement 30 : 22 morceaux, index en 17 s, hit@1 = 0.67, hit@3 = 0.87. Meilleur hit@1, mais un morceau melange plusieurs sujets (rate les chiffons et la courroie C1 dans les gros fichiers).

## Décision
On prend 150 mots avec un chevauchement de 30, car c'est le meilleur hit@1 (0.67) avec le meme hit@3 que 60 mots, et l'index est le plus rapide a construire.

## Conséquences
En seance 11 le LLM devra lire jusqu'a 450 mots de contexte avec k = 3, donc des reponses plus lentes et un petit modele qui peut se perdre dans des morceaux qui parlent de plusieurs choses. Il faudra reconstruire l'index a chaque changement du corpus et resurveiller hit@1 et hit@3, et repasser a 60 mots si le LLM repond moins bien.