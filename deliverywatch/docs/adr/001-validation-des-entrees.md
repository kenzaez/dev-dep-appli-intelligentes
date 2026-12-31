# ADR 001 : valider les entrées et répondre sans modèle
**Statut :** acceptée

**Contexte.** L'API reçoit des commandes tapées par des humains ou d'autres programmes. Une valeur absurde donne un score absurde.

**Options.** 1) Tout accepter. 2) Corriger en silence. 3) Refuser avec un message.

**Décision.** Refuser avec le code 422 : types, bornes réalistes, champs inconnus et dates incohérentes (`api/schemas.py`).
Le poids, le volume et la distance peuvent être absents, car ils le sont parfois dans Olist. Sans modèle chargé, l'API répond 503
et `/health` le signale. Si la date promise est dépassée, une règle répond sans appeler le modèle.

**Conséquences.** Une faute de frappe dans un nom de champ est vue tout de suite. Une commande réelle hors bornes serait refusée : il faudrait élargir la borne.
