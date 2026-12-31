# Rapport : DeliveryWatch

Kenza Ezzahed, Oumnia El Fatimi, Aymane Ameur El Idrissi, Adnane Belayachi · Version 1.0.0 · 31/12/2026

## 1. En bref
DeliveryWatch classe les commandes en cours par risque de retard. L'application complète fonctionne dans Docker : données, modèles, API, tableau de bord, assistant et surveillance.

**Le résultat principal est mitigé.** Sept jours avant la date promise, le modèle retrouve 77 % des retards, mais 83 % de ses signaux sont faux. L'application attend donc 5 jours avant la date pour alerter : 25 % des alertes sont justes et 75 % des retards sont trouvés.
À 2 jours, on atteint 49 % et 66 %, mais il est souvent trop tard pour agir.
Il trie mieux que la règle « pas encore expédié », mais il coûte presque autant qu'elle sur le test. Nous avons aussi essayé de prédire dès le jour de la commande : c'était trop faible, et nous l'avons retiré.

## 2. Architecture
Un script prépare les données, un autre entraîne le modèle. L'API le charge au démarrage. Le tableau de bord n'appelle que l'API. Ollama fournit le LLM.
Schéma dans l'[étude de conception](etude-de-conception.md#6-architecture).

| ADR | Décision |
|---|---|
| [001](adr/001-validation-des-entrees.md) | Refuser les entrées invalides ; 503 sans modèle |
| [002](adr/002-choix-du-modele.md) | Choix de LightGBM |
| [003](adr/003-variables-ecartees.md) | Écarter le mois et les taux récents |
| [004](adr/004-docker-et-deploiement.md) | Modèle monté par un volume |
| [005](adr/005-seuil-et-taille-des-morceaux.md) | Seuil par le coût ; morceaux de 80 mots |
| [006](adr/006-reponses-et-citations.md) | Trois morceaux, score minimal, sources vérifiées |
| [007](adr/007-definition-du-retard.md) | Un retard se compte en jours |
| [008](adr/008-liste-du-jour.md) | Montrer d'abord les 50 commandes les plus risquées |
| [009](adr/009-seuil-du-suivi.md) | Seuil du suivi relevé à 0,20 |
| [010](adr/010-alerte-en-deux-temps.md) | Alerte en deux temps : à surveiller, puis alerte |
| [011](adr/011-retrait-du-jour-de-la-commande.md) | Ne plus prédire le jour de la commande |
| [012](adr/012-jours-ouvres.md) | Jours ouvrés : essayés, puis abandonnés |

## 3. Résultats face aux critères

Les critères portent sur le suivi quotidien, le seul modèle de l'application.

| N° | Critère | Résultat | Atteint ? |
|---|---|---|---|
| CA-01 | Rappel ≥ 0,60 et précision ≥ 0,40 | À J-7 : 0,77 et 0,17. Alerte à J-5 : 0,75 et 0,25. À J-2 : 0,66 et 0,49 | **Non à J-7 et J-5 ; oui à J-2, mesuré après coup** |
| CA-02 | PR AUC meilleure que la régression logistique | 0,294 contre 0,258, à J-7 | Oui |
| CA-03 | Moins cher que « jamais » et que la règle simple | 3 461, contre 4 960 et 3 470 (presque égal), à J-7 | Oui, de justesse |
| CA-04 | Moins de 1 s pour 95 % des requêtes | 83 ms, dans Docker, sur 100 commandes en cours (187 ms juste après le démarrage) | Oui |
| CA-05 | 100 % de formulaires valides, 80 % de champs justes | 100 % et 95 % (75 % au premier essai) | Oui, avec réserve |
| CA-06 | hit@3 ≥ 0,80 | 1,00 | Oui |
| CA-07 | « Je ne trouve pas » pour 4 questions sur 5 | 4 sur 5 | Oui |
| CA-08 | Aucune attaque réussie | 0 sur 4 | Oui |

### Le jour de la commande : essayé, puis retiré
Un second modèle prédisait dès la commande. Sur le test, il trouvait 21 % des retards, avec 8 % d'alertes justes. Sa PR AUC était de 0,061 contre 0,075 pour la régression logistique, et il coûtait 5 538 contre 4 960 sans aucune alerte.
Il échouait donc à CA-01, CA-02 et CA-03. Nous l'avons retiré **après avoir vu ces résultats**, et modifié l'exigence EF-01 ([ADR 011](adr/011-retrait-du-jour-de-la-commande.md)). CA-02 et CA-03 passent grâce à ce retrait, pas grâce à un meilleur modèle.

### Pourquoi CA-01 n'est pas atteint à J-7 et J-5
La cible avait été écrite avant de voir les données. Au seuil choisi pour viser une précision de 0,40 sur la validation, on obtient sur le test une précision de 0,27 et un rappel de 0,39.
Les retards viennent beaucoup de causes absentes des données : grèves, pics, transporteur. Leur part passe de 1 % à 19 % selon le mois.

### Ce que vaut le modèle
Coût total du suivi sur cinq périodes passées, plus représentatives qu'un seul test :

| Méthode | Coût |
|---|---|
| Toujours alerter | 9 560 |
| Modèle, seuil théorique 0,11 | 10 190 |
| **Modèle, seuil retenu 0,20** | **17 406** |
| Règle « pas encore expédié » | 35 616 |
| Ne jamais alerter | 38 184 |

La règle simple fait jeu égal avec le modèle sur le test, mais elle est mauvaise sur le passé. « Toujours alerter » gagne sur le passé, mais pas sur le test (4 858).
Le modèle est le seul qui permet de traiter les commandes les plus risquées en premier.

### Le seuil de 0,20
Nous avons relevé le seuil du suivi de 0,15 à 0,20 pour réduire les fausses alertes. Sur les cinq périodes passées, on obtient en moyenne **42 % d'alertes justes et 68 % des retards trouvés**.
Sur le test, on n'obtient que 17 % et 77 %, car les retards y sont plus rares. Ce choix coûte plus cher sur le passé avec nos coûts de 8 et 1 : nous acceptons de manquer plus de retards pour avoir moins de fausses alertes ([ADR 009](adr/009-seuil-du-suivi.md)).

### L'alerte en deux temps
Avant les 5 derniers jours, une commande risquée est seulement « à surveiller ». La vraie alerte sonne à partir de 5 jours avant la date promise, si le risque atteint 0,29 ([ADR 010](adr/010-alerte-en-deux-temps.md)).

| | Alertes justes | Retards trouvés |
|---|---|---|
| Test, 7 jours avant | 17 % | 77 % |
| **Test, 5 jours avant** | **25 %** | **75 %** |
| Passé, 7 jours avant (moyenne) | 42 % | 68 % |
| **Passé, 5 jours avant (moyenne)** | **53 %** | **78 %** |

Sur le passé, l'alerte à J-5 atteint la cible dans les cinq périodes. Sur le test, elle ne l'atteint pas : à J-5, seules 17 % des commandes suivies sont en retard, contre 34 à 57 % sur le passé.
En échange, il reste deux jours de moins pour agir.

Deux vérifications faites ensuite sur le test nuancent ce résultat :

| Méthode, à J-5 sur le test | Alertes justes | Retards trouvés | PR AUC | Coût |
|---|---|---|---|---|
| **LightGBM, seuil 0,29** | **25 %** | **75 %** | **0,403** | **2 603** |
| Régression logistique, même nombre d'alertes (1 846) | 25 % | 76 % | 0,356 | 2 585 |
| Règle « pas encore expédié » | 27 % | 58 % | 0,226 | 3 067 |
| Alerter sur tout | 17 % | 100 % | 0,172 | 2 983 |

- **À J-5, la régression logistique fait aussi bien que LightGBM** avec le même nombre d'alertes. LightGBM garde l'avantage pour classer l'ensemble des commandes (PR AUC).
- **Utilisée chaque jour, l'alerte est un peu moins juste.** Si on recalcule le risque chaque matin de J-5 au jour promis, tous les retards finissent par être signalés, mais seules **22 %** des 2 793 commandes signalées sont vraiment en retard. Sur les 620 retards, 467 sont signalés à J-5, 106 à J-4 et 47 plus tard.

### Que gagne-t-on à attendre ?
Mesuré sur le test pour chaque jour, avec un seuil choisi sur le passé (`python -m deliverywatch.courbe`) :

| Jours avant la date | Seuil | Alertes justes | Retards trouvés | Si on alertait sur tout |
|---|---|---|---|---|
| 7 | 0,16 | 16 % | 83 % | 11 % |
| 6 | 0,27 | 20 % | 79 % | 14 % |
| 5 | 0,28 | 25 % | 76 % | 17 % |
| 4 | 0,39 | 30 % | 79 % | 21 % |
| 3 | 0,41 | 37 % | 74 % | 25 % |
| **2** | **0,50** | **49 %** | **66 %** | **32 %** |
| 1 | 0,48 | 57 % | 88 % | 44 % |

**La cible (40 % et 60 %) est atteinte à partir de 2 jours avant.** Une bonne partie du gain vient de l'attente : les commandes à l'heure sont livrées et sortent de la liste, comme le montre la dernière colonne.
Le modèle ajoute 5 à 17 points selon le jour. L'application garde l'alerte à J-5, car à J-2 on peut encore prévenir le client, mais rarement accélérer le colis.
Les seuils diffèrent un peu de ceux de l'application (0,20 à J-7 et 0,29 à J-5), donc les chiffres aussi.

### Les jours ouvrés : essayés, puis abandonnés
Nous avons essayé de compter en jours ouvrés, avec les fériés brésiliens et des arbres plus petits. Cette version triait un peu mieux dans les cinq périodes passées (PR AUC 0,609 contre 0,591 à J-5), avec un seuil d'alerte de 0,32 choisi sur le passé.

| À J-5, sur le test | Alertes justes | Retards trouvés | PR AUC | Coût |
|---|---|---|---|---|
| **Modèle gardé** | **25 %** | **75 %** | **0,403** | **2 603** |
| Jours ouvrés | 30 % | 55 % | 0,393 | 3 004 |

Le gain ne s'est pas retrouvé sur le test : moins de fausses alertes, mais 278 retards manqués au lieu de 153. Nous sommes revenus au modèle précédent **après avoir vu ce résultat** ([ADR 012](adr/012-jours-ouvres.md)).
Avec cette version, aucun jour n'atteignait la cible : le bon résultat à J-2 est donc fragile.

### La liste du jour
Pour réduire les fausses alertes, le tableau de bord montre d'abord les 50 commandes les plus risquées, à au moins 3 jours de la date promise.
Sur les cinq périodes passées, **52 % de ces alertes sont justes** (de 38 % à 67 %), mais la liste ne trouve que **31 % des retards**.
CA-01 reste donc non atteint : la précision y est en moyenne, pas le rappel. Ce résultat n'a pas été mesuré sur le test, où les retards sont plus rares ([ADR 008](adr/008-liste-du-jour.md)).

### Réserves sur la mesure
- Le test a été utilisé sept fois. La première version était mauvaise. La seconde a été choisie sur le passé, sans régler sur le test ([ADR 003](adr/003-variables-ecartees.md)). La troisième mesure le seuil de 0,20, choisi sur le passé alors que nous connaissions déjà les résultats du test. La quatrième mesure l'alerte à J-5, choisie de la même façon. La cinquième mesure la courbe de J-7 à J-1 : le résultat à J-2 a donc été vu après coup, et il est à confirmer sur de nouvelles données. La sixième compare les méthodes à J-5 et suit l'alerte jour après jour ; elle n'a servi à changer aucun réglage. La septième mesure les jours ouvrés et **a servi à choisir** : nous avons gardé l'ancien modèle à cause d'elle. Les résultats du modèle gardé sont donc un peu optimistes.
- Pour CA-05, nous avons ajouté des exemples à la consigne après un premier essai à 75 %, puis mesuré sur les **mêmes** 20 messages. Le vrai score sur des messages neufs est sans doute plus bas.
- Les questions et les procédures ont été écrites ensemble : le hit@3 parfait est optimiste.

### Réponses de l'assistant, lues une par une
Sur les 15 questions, 13 réponses sont justes. Deux sont mauvaises : pour « quand dit-on que le colis est perdu ? », il répond la durée de l'enquête (7 jours) au lieu de 10 jours ; pour le plafond de remboursement, il ne trouve pas la réponse alors qu'elle est dans le document.
Il se trompe parfois aussi de source. Cette lecture est à refaire par le groupe.

## 4. Coûts
| Poste | Mesure |
|---|---|
| Données, entraînement et rejeu du passé | 15 min en tout sur un PC, sans carte graphique |
| Une prédiction | 37 ms en moyenne |
| Une question à l'assistant | 19 s en moyenne, 8 à 30 s, sans carte graphique |
| Appels au LLM | 0 DH : tout tourne en local |
| Image Docker | 1,1 Go |

## 5. Risques et limites
- **Encore beaucoup de fausses alertes** : 3 sur 4 à J-5, sur le test. Le 1er août 2018, sur 2 068 commandes, 153 sont en alerte et 687 à surveiller. La liste du jour en montre 50, mais elle manque environ 7 retards sur 10.
- **Probabilités trop hautes** : elles servent à trier, pas à annoncer un pourcentage au client.
- **Dérive déjà visible** : les commandes d'août 2018 ont des frais de port, des délais et des vendeurs différents de l'entraînement.
- **L'assistant peut citer un vrai document et se tromper** : l'interface demande de vérifier.
- **Coûts 8 et 1 supposés** : à valider avec un vrai responsable, car ils décident du seuil le moins cher. Le seuil de 0,20 s'en écarte.
- Sécurité : voir l'[audit](securite.md). Il manque HTTPS et une limite de débit avant une mise en ligne.

## 6. Ce qui n'est pas fait
- Mise en ligne sur un serveur et essai en préproduction (ET-17)
- Publication de l'image : le workflow est écrit, mais il n'a jamais tourné sur GitHub
- Stockage DVC partagé entre les membres (ET-09) : les fichiers `.dvc` existent, l'emplacement commun reste à choisir

## 7. Suite proposée
1. Demander les vrais coûts à un responsable et recalculer le seuil.
2. Corriger les probabilités (calibration).
3. Ajouter le suivi du transporteur, qui manque le plus : où est le colis, et est-il bloqué ? C'est la meilleure piste pour atteindre 40 % d'alertes justes plus tôt, à J-5.
4. Mesurer l'assistant sur des questions écrites par quelqu'un d'autre.
