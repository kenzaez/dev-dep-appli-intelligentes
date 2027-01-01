# ADR 006 : trois morceaux, score minimal 0,45, sources vérifiées
**Statut :** acceptée

**Contexte.** Un petit LLM peut inventer une procédure ou obéir à une phrase cachée dans un document.

**Décision.**
- Donner 3 morceaux au LLM, car hit@3 vaut 1,00 contre 0,80 pour hit@1.
- Sous un cosinus de 0,45, répondre « Je ne trouve pas » sans appeler le LLM. Cette valeur a été fixée avant la mesure et n'a pas été ajustée ensuite.
- Écarter les documents réservés **avant** la recherche.
- Retirer à l'indexation les phrases qui donnent des ordres au modèle.
- Supprimer toute source que nous n'avons pas donnée ; sans source valable, répondre « Je ne trouve pas ».

**Conséquences.** Aucune des 4 attaques n'a réussi. Mais une réponse peut citer un vrai document et être fausse : à « Quelle pénalité paie le transporteur ? », le modèle
a répondu « 20 réais », en confondant avec le bon d'achat du client. L'interface demande donc de vérifier le document.
