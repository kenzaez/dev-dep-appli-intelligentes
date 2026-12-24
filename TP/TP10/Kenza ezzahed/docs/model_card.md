# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 24/12/2026 · Équipe : Kenza Ezzahed (groupe à compléter)

## Ce que fait le modèle
Le modèle reçoit un relevé de quatre capteurs d'une machine et rend une probabilité de panne, avec une alerte si elle
atteint le seuil. Le chef d'équipe décide de la suite : le modèle n'arrête aucune machine.
C'est une régression logistique (C = 1,0) sur des variables standardisées, avec scikit-learn.

## Données
Les données sont **synthétiques**, produites par `maintai/dataset.py` (graine 42) : 5 000 relevés, dont 678 pannes (13,6 %).

| Variable | Unité | Plage observée |
|---|---|---|
| `temperature_c` | °C | 23,5 à 94,5 |
| `vibration_mm_s` | mm/s | 0 à 22,2 |
| `load_pct` | % de la capacité | 20 à 100 |
| `runtime_hours` | heures cumulées | 3 à 20 000 |

La cible est `failure` (1 = panne). Découpage : 4 000 relevés pour l'entraînement et 1 000 pour le test, avec la même
proportion de pannes (découpage stratifié).

## Performances
Sur le jeu de test (1 000 relevés, 136 pannes), au seuil 0,15 :

| Mesure | MaintAI | « Jamais de panne » |
|---|---|---|
| Rappel | 0,875 | 0 |
| Précision | 0,500 | 0 (aucune alerte) |
| F1 | 0,636 | 0 |
| Exactitude | 0,864 | 0,864 |
| Coût (DH) | 348 500 | 1 360 000 |

Matrice de confusion : 119 pannes vues, 17 ratées, 119 fausses alertes, 745 relevés sains sans alerte.
Mesures sans seuil : AUC 0,944 et AP 0,760. L'exactitude est la même que celle de la baseline : elle ne dit rien ici.

## Seuil d'alerte
Seuil utilisé : 0,15

C'est le moins cher des 19 seuils testés, pour une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH (ADR 009).
Il coûte 348 500 DH pour 1 000 relevés, contre 433 000 DH à l'ancien seuil 0,30. Le seuil théorique est 0,130.

## Ce qui compte pour le modèle

| Variable | Coefficient (par écart-type) | Permutation (baisse de l'AP) |
|---|---|---|
| `vibration_mm_s` | 2,164 | 0,519 |
| `temperature_c` | 1,370 | 0,171 |
| `load_pct` | 1,248 | 0,162 |
| `runtime_hours` | 0,718 | 0,055 |

Les deux méthodes donnent le même ordre. Pour une alerte, `/v1/explain` rend la contribution de chaque variable au logit :
base + contributions redonne la probabilité de `/v1/predict`. Cela explique le modèle, pas la cause physique de la panne.

## Limites
- **Données synthétiques :** les performances sur de vraies machines sont inconnues, et restent à mesurer avant tout usage réel.
- **Erreurs restantes :** au seuil 0,15, une panne sur huit est ratée et une alerte sur deux est fausse.
- **Variables absentes :** le modèle ignore le type de machine, l'historique d'entretien, le bruit ou la pression.
- **Un relevé isolé :** il ne voit pas l'évolution dans le temps, par exemple une vibration qui monte depuis une semaine.
- **Hors des plages d'entraînement :** l'API accepte jusqu'à 150 °C et 100 000 h ; au-delà des plages ci-dessus, le
  modèle extrapole.
- **Seuil lié aux coûts :** si les coûts changent, 0,15 n'est plus forcément le bon choix.

## Usage prévu
Aider un chef d'équipe à choisir les machines à inspecter en premier, et servir de support pédagogique.
Il ne doit pas servir à arrêter une machine automatiquement, à remplacer la maintenance préventive ou les consignes de
sécurité, ni à désigner la cause d'une panne ou à évaluer un technicien.
