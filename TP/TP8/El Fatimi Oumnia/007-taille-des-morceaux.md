# ADR 007 : taille des morceaux de l'index de recherche

Date : 10/12/2026 · Auteurs : El Fatimi Oumnia

## Contexte
MaintAI doit trouver le passage qui répond à la question d'un technicien.
Le corpus contient 17 documents (2 367 mots) : notices, procédures et rapports.
On les découpe en morceaux avant de calculer les vecteurs avec `qwen3-embedding:0.6b`.
La taille des morceaux change la qualité de la recherche. Elle change aussi la quantité de texte que le LLM lira en séance 11.

## Options étudiées
J'ai testé trois tailles avec les 15 questions de `rag_eval/questions.jsonl`, sur mon portable sans carte graphique.

| Taille, chevauchement | Morceaux | Index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 137 | 0.53 | 0.80 |
| 60, 15 | 55 | 115 | 0.60 | 0.87 |
| 150, 30 | 22 | 125 | 0.67 | 0.87 |

1. **30 mots, chevauchement 10** : les morceaux sont précis, mais ils perdent souvent le contexte. C'est le moins bon résultat, et l'index est le plus long à construire.
2. **60 mots, chevauchement 15** (valeur par défaut) : même hit@3 que 150 mots, mais hit@1 plus faible. Le LLM aurait environ 180 mots à lire.
3. **150 mots, chevauchement 30** : meilleur hit@1, et hit@3 égal à celui de 60 mots. Le LLM aurait environ 450 mots à lire.

## Décision
**Je choisis des morceaux de 150 mots, avec un chevauchement de 30.**
Le bon passage arrive plus souvent en première position : 10 fois sur 15, contre 9 fois avec 60 mots.
Pour moi, c'est plus important que d'avoir un texte plus court.

## Conséquences
- Le LLM lira environ 450 mots (600 à 700 tokens) avec 3 morceaux. Les réponses seront sûrement plus lentes.
- Un petit modèle peut se perdre dans un long texte. Si c'est un problème, j'essaierai 2 morceaux au lieu de 3.
- Un long morceau peut mélanger deux sujets. Deux questions sont ratées à hit@3 avec 150 mots mais pas avec 60 (les chiffons et la courroie).
- Il n'y a que 15 questions. La différence entre 60 et 150 mots est d'une seule question. Il faudra refaire le test avec plus de questions.
- Si on change la taille ou le modèle, il faut reconstruire l'index (`python -m maintai.rag.index --taille 150 --chevauchement 30`).