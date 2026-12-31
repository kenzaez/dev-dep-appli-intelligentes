# ADR 012 : compter en jours ouvrés (essayé, puis abandonné)
**Statut :** rejetée, **après avoir vu le test** ; l'application garde le modèle et les seuils de l'[ADR 010](010-alerte-en-deux-temps.md)

**Contexte.** Le modèle compte en jours calendaires. Or dix jours avec un week-end prolongé ne valent pas dix jours ordinaires. Les fériés sont connus d'avance : les utiliser n'est pas une fuite du futur.

**Options.** Comparées sur cinq périodes passées, sans le test, 5 jours avant la date promise :

| Option | PR AUC | Périodes où elle fait mieux |
|---|---|---|
| Modèle actuel | 0,591 | |
| **Jours ouvrés, fériés et arbres plus petits** | **0,609** | **5 sur 5** |
| La même, avec les délais du trajet et du vendeur | 0,622 | 4 sur 5 |
| Retards en cours dans le pays et l'État (essai à part) | 0,590 | 3 sur 5 |

Nous avions choisi la deuxième, la plus régulière et sans changement d'API. Avec la règle de l'ADR 010, le seuil d'alerte passait de 0,29 à 0,32. Nous l'avons ensuite mesurée une fois sur le test :

| | Modèle actuel | Jours ouvrés |
|---|---|---|
| Passé, J-5 : alertes justes / retards trouvés | 53 % / 78 % | 54 % / 76 % |
| Test, J-5 : alertes justes / retards trouvés | **25 % / 75 %** | 30 % / 55 % |
| Test, J-5 : PR AUC | 0,403 | 0,393 |
| Test, J-5 : coût | **2 603** | 3 004 |
| Test, J-7 : PR AUC | 0,294 | 0,294 |
| Test, J-7 : coût | **3 461** | 3 511 |

**Décision.** Garder le modèle actuel. Les jours ouvrés donnent moins de fausses alertes (780 au lieu de 1 379), mais manquent bien plus de retards (278 au lieu de 153). Pour le responsable, un retard manqué est plus grave.

**Conséquences.**
- **Ce retour en arrière a été décidé après avoir vu le test.** Le test a donc servi à choisir entre deux modèles : les résultats du modèle gardé sont un peu optimistes et sont à confirmer sur de nouvelles données.
- Avec les jours ouvrés, CA-03 n'était plus atteint et aucun jour n'atteignait CA-01.
- Le gain sur le passé était petit et ne s'est pas retrouvé sur le test. Continuer à régler le modèle sur ces données a peu de chances d'aider.
