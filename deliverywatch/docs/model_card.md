# Fiche du modèle : DeliveryWatch

Version : 1.0.0 · Date : 31/12/2026 · Équipe : Kenza Ezzahed, Oumnia El Fatimi, Aymane Ameur El Idrissi, Adnane Belayachi

## Ce que fait le modèle
Il estime la probabilité qu'une commande soit livrée **un jour après la date promise ou plus tard**. Un modèle LightGBM, `suivi`, recalcule le risque chaque jour.
Il connaît la commande, le produit, le trajet, le vendeur, les jours écoulés, les jours restants et si le colis est expédié.

Si la date promise est dépassée, une simple règle répond et le modèle n'est pas appelé.

## Usage prévu
Trier les commandes en cours pour qu'un responsable logistique décide qui contacter. Une personne décide toujours.

## Usages interdits
- Sanctionner ou classer un vendeur à partir du score
- Refuser une commande ou un client
- Envoyer des messages automatiquement
- L'utiliser hors du Brésil ou sur une autre marketplace sans nouvel entraînement

## Données
Olist, commandes de 2016 à 2018 : 98 666 commandes préparées, dont 96 470 livrées et utilisables (2 196 exclues, sans date de
livraison ou annulées). **6,77 % sont en retard.** Pas de nom ni d'adresse ; les identifiants ne sont pas des variables.

| Partie | Commandes | Période d'achat | En retard |
|---|---|---|---|
| Entraînement | 67 379 | jusqu'au 14/04/2018 | 7,84 % |
| Validation | 14 606 | jusqu'au 20/06/2018 | 4,31 % |
| Test | 14 485 | jusqu'au 29/08/2018 | 4,28 % |

Le modèle final est réentraîné sur entraînement et validation, avec les seules commandes dont l'issue était déjà connue.

## Performances
Sur le test. Coût = 8 × retards manqués + 1 × fausses alertes.

**Suivi, 7 jours avant la date promise** (5 478 commandes encore en cours, 620 retards) :

| Méthode | Rappel | Précision | PR AUC | Coût |
|---|---|---|---|---|
| **LightGBM (retenu)** | **0,765** | **0,171** | **0,294** | **3 461** |
| Régression logistique | 0,750 | 0,172 | 0,258 | 3 479 |
| Forêt aléatoire | 0,824 | 0,138 | 0,261 | 4 056 |
| Règle : « pas encore expédié » | 0,682 | 0,183 | 0,161 | 3 470 |
| Toujours alerter | 1,000 | 0,113 | 0,113 | 4 858 |
| Ne jamais alerter | 0 | 0 | 0,113 | 4 960 |

Matrice de confusion : 474 retards vus, 146 manqués, 2 293 fausses alertes, 2 565 commandes à l'heure sans alerte.

**Alerte, 5 jours avant la date promise** (3 603 commandes encore en cours, 620 retards) : rappel **0,753**, précision **0,253**, PR AUC 0,403, coût 2 603.
467 retards vus, 153 manqués, 1 379 fausses alertes. Sur cinq périodes passées : 53 % d'alertes justes et 78 % des retards trouvés en moyenne.

**Selon le jour** (test, seuils choisis sur le passé) : précision 0,37 et rappel 0,74 à J-3 ; **0,49 et 0,66 à J-2** ; 0,57 et 0,88 à J-1. Courbe complète dans le [rapport](rapport.md).

**Le jour de la commande :** un second modèle a été essayé, puis retiré. Il coûtait plus cher que de ne jamais alerter ([ADR 011](adr/011-retrait-du-jour-de-la-commande.md)).

## Seuil d'alerte
- `suivi`, à 5 jours ou moins de la date promise : 0,29, c'est une **alerte** (ADR 010)
- `suivi`, plus tôt : 0,20, « à surveiller » ; seuil relevé pour réduire les fausses alertes (ADR 009). Le moins cher sur la validation était 0,15.

Sur cinq périodes passées, le seuil de 0,20 donne en moyenne 42 % d'alertes justes et 68 % des retards trouvés. Les probabilités sont trop hautes sur le test :
25 % en moyenne au suivi, pour 11 % de retards réels. Il faut lire le score comme un ordre de priorité, pas comme un pourcentage exact.

## Ce qui compte pour le modèle
Suivi, baisse de la PR AUC quand on mélange la variable : colis expédié (0,089), jours écoulés (0,075), jours restants (0,047),
jours depuis l'expédition (0,037), distance (0,025).

## Limites
- **Beaucoup de fausses alertes** : environ 3 alertes sur 4 à J-5, sur le test.
- **La liste du jour (50 commandes) est plus juste mais manque plus de retards** : 52 % d'alertes justes et 31 % des retards trouvés, en moyenne sur cinq périodes passées.
- **Le test a été regardé sept fois.** Une première version était mauvaise ; la nouvelle a été choisie sur des périodes passées, pas
  sur le test, mais le résultat final n'est plus totalement neuf. Les suivantes ont servi à mesurer le seuil de 0,20, l'alerte à J-5, la courbe de J-7 à J-1, à comparer les méthodes à J-5, puis à rejeter une version en jours ouvrés ([ADR 012](adr/012-jours-ouvres.md)). Ce dernier choix a été fait après avoir vu le test : les résultats sont un peu optimistes.
- **Le taux de retard change beaucoup** : de 1 % à 19 % selon le mois. Le modèle ne prévoit ni grève ni pic.
- **Le transporteur est absent des données** : le modèle n'indique pas la cause du retard.
- **Une seule marketplace, au Brésil, de 2016 à 2018.**

## Surveillance
`/stats` pour le service, `python -m deliverywatch.drift` pour les données. Aucun nouveau modèle ne part sans validation humaine.
