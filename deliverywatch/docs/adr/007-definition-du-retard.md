# ADR 007 : un retard se compte en jours
**Statut :** acceptée

**Contexte.** Dans Olist, la date promise est toujours à minuit. Une commande livrée à 18 h le jour promis semble donc « en retard » si on compare les heures.

**Options.** 1) Comparer les heures : 7 826 retards, soit 8,11 %, le chiffre souvent publié. 2) Comparer les jours : 6 534 retards, soit 6,77 %.

**Décision.** Comparer les jours. Un client livré le jour promis n'est pas en retard.

**Conséquences.** Nos résultats ne se comparent pas directement aux études qui utilisent 8,11 %.
