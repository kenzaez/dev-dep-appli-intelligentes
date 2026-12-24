# ADR 009 : choisir le seuil d’alerte par le coût des erreurs

Date : 24/12/2026 · Auteurs : EL FATIMI OUMNIA

## Contexte
Le chef d’atelier trouve qu’il y a trop de pannes imprévues. Une panne ratée coûte 10 000 DH et une fausse alerte 1 500 DH : le seuil d’alerte doit tenir compte de cet écart.

## Options étudiées
Chiffres pour 1 000 relevés du jeu de test.

- **Seuil 0,30 (actuel)** : moins d’alertes, mais 34 pannes ratées ; coût de 433 000 DH.
- **Seuil 0,35 (meilleur F1)** : bon équilibre entre rappel et précision, mais il traite les deux erreurs comme équivalentes ; 38 pannes ratées, 459 500 DH.
- **Seuil 0,15 (le moins cher)** : seulement 17 pannes ratées et 348 500 DH, mais une alerte sur deux est fausse.

## Décision
Nous retenons le seuil **0,15**, car c’est celui qui coûte le moins à l’atelier parmi les seuils testés (de 0,05 à 0,95).

## Conséquences
- Économie de 84 500 DH pour 1 000 relevés par rapport au seuil 0,30.
- L’atelier reçoit 238 alertes, dont 119 vraies et 119 fausses : la charge de contrôle augmente.
- Il reste 17 pannes non détectées.
- Il faut surveiller la dérive des données et recalculer le seuil si les coûts ou le modèle changent.