# ADR 007 : taille des morceaux de l'index de recherche

Date : 10/12/2026 · Auteurs : Kenza Ezzahed

## Contexte
MaintAI doit retrouver le passage de document (notice, procédure, rapport) qui répond à la question d'un technicien.
Les 17 documents du corpus (2 367 mots) sont découpés en morceaux avant le calcul des vecteurs
(`qwen3-embedding:0.6b`) : la taille du morceau décide à la fois de la qualité de la recherche et de la quantité de texte
que le LLM devra lire en séance 11.

## Options étudiées
Mesures sur les 15 questions de `rag_eval/questions.jsonl`, sur mon portable sans carte graphique :

| Taille, chevauchement | Morceaux | Index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 137 | 0.53 | 0.80 |
| 60, 15 | 55 | 115 | 0.60 | 0.87 |
| 150, 30 | 22 | 125 | 0.67 | 0.87 |

1. **30 mots, chevauchement 10** : morceaux très précis, mais une réponse est souvent coupée de son contexte
   (le nom de la machine dans un morceau, le chiffre dans le suivant). C'est le pire sur hit@1 comme sur hit@3,
   et l'index est le plus long à construire (118 morceaux).
2. **60 mots, chevauchement 15** (valeur par défaut) : même hit@3 que 150 mots, hit@1 plus faible (0.60). Morceaux courts :
   3 morceaux ≈ 180 mots à lire pour le LLM.
3. **150 mots, chevauchement 30** : le meilleur hit@1 (0.67) et le meilleur hit@3 (0.87, à égalité). Un morceau contient
   presque une section entière d'une procédure. 3 morceaux ≈ 450 mots à lire pour le LLM.

## Décision
**Morceaux de 150 mots, chevauchement de 30.** C'est l'option la plus juste sur nos mesures : le bon passage arrive
en tête plus souvent (10/15 contre 9/15 à 60 mots), et il est toujours parmi les trois premiers aussi souvent qu'avec 60 mots.
En séance 11 le LLM répondra à partir des morceaux trouvés : un morceau correct en première position compte plus que
quelques mots de consigne économisés.

## Conséquences
- **Coût en séance 11** : avec k = 3, le LLM lira environ 450 mots (≈ 600 à 700 tokens) de contexte en plus de la question,
  contre ≈ 180 mots à 60 mots par morceau. Sur `qwen2.5:1.5b` sans carte graphique (≈ 5 à 8 s par réponse courte aujourd'hui),
  il faut s'attendre à des réponses plus lentes, et un petit modèle se perd plus facilement dans un long contexte.
  Si c'est trop lent, essayer k = 2 (≈ 300 mots) avant de réduire la taille.
- Les morceaux longs mélangent parfois deux sujets : deux questions ratées à hit@3 (« chiffons pleins d'huile »,
  « courroie du compresseur C1 ») le sont à 150 mots mais pas à 60 ; à surveiller si le corpus s'agrandit.
- La mesure porte sur 15 questions seulement : une question vaut 0,07 de hit@k. La différence 0,60 / 0,67 est d'une question ;
  à refaire avec plus de questions avant de figer ce choix.
- Changer de taille ou de modèle d'embedding oblige à reconstruire l'index (`python -m maintai.rag.index --taille 150 --chevauchement 30`).
