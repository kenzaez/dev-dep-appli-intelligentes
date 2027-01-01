"""Expliquer le modèle : quelles variables comptent, et pourquoi CE score.

Les contributions d'un score sont des valeurs SHAP, sur l'échelle du logit :
  base + somme des contributions = logit, et sigmoïde(logit) = la probabilité rendue.
"""
import math

import numpy as np
from sklearn.inspection import permutation_importance

from deliverywatch.config import CATEGORIELLES, SEED

LIBELLES = {
    "delai_estime_jours": "délai promis (jours)", "delai_expedition_jours": "délai laissé au vendeur (jours)",
    "mois": "mois d'achat", "jour_semaine": "jour de la semaine", "prix_total": "prix total",
    "frais_port": "frais de port", "nb_articles": "nombre d'articles", "nb_vendeurs": "nombre de vendeurs",
    "poids_g": "poids", "volume_cm3": "volume", "categorie": "catégorie du produit",
    "distance_km": "distance vendeur-client", "etat_client": "État du client", "etat_vendeur": "État du vendeur",
    "vendeur_taux_retard": "retards passés du vendeur", "vendeur_nb_commandes": "commandes passées du vendeur",
    "trajet_taux_retard": "retards passés sur ce trajet", "taux_retard_recent": "retards récents, tous vendeurs",
    "jours_ecoules": "jours depuis l'achat", "jours_restants": "jours avant la date promise",
    "expediee": "colis remis au transporteur", "jours_depuis_expedition": "jours depuis l'expédition",
}


def importance_permutation(modele, X, y, n_max: int = 5000) -> dict:
    """La baisse de PR AUC quand on mélange une variable : plus elle est grande, plus la variable compte."""
    if len(X) > n_max:
        X = X.sample(n_max, random_state=SEED)
        y = y.loc[X.index]
    r = permutation_importance(modele, X, y, scoring="average_precision", n_repeats=5, random_state=SEED)
    paires = sorted(zip(X.columns, r.importances_mean, strict=True), key=lambda p: -p[1])
    return {nom: round(float(v), 4) for nom, v in paires}


def contributions(modele, X) -> dict:
    """Ce que chaque variable ajoute au score d'UNE commande (une ligne), de la plus forte à la plus faible."""
    prep, clf = modele.named_steps["prep"], modele.named_steps["clf"]
    Z = prep.transform(X)
    if hasattr(clf, "booster_"):                       # LightGBM calcule lui-même les valeurs TreeSHAP exactes
        valeurs = clf.booster_.predict(Z, pred_contrib=True)[0]
        noms = CATEGORIELLES + [c for c in X.columns if c not in CATEGORIELLES]
        contrib, base = dict(zip(noms, valeurs[:-1], strict=True)), float(valeurs[-1])
    elif hasattr(clf, "coef_"):                        # régression logistique : coefficient x valeur
        Z = Z.toarray() if hasattr(Z, "toarray") else np.asarray(Z)
        contrib, base = dict.fromkeys(X.columns, 0.0), float(clf.intercept_[0])
        for colonne, v in zip(prep.get_feature_names_out(), clf.coef_[0] * Z[0], strict=True):
            groupe, reste = colonne.split("__", 1)
            nom = reste if groupe == "num" else next(c for c in CATEGORIELLES if reste.startswith(c + "_"))
            contrib[nom] += v
    else:
        raise ValueError(f"Pas d'explication exacte pour {type(clf).__name__}")
    logit = base + sum(contrib.values())
    triees = sorted(contrib.items(), key=lambda p: -abs(p[1]))
    return {"base": round(base, 4), "contributions": {k: round(float(v), 4) for k, v in triees},
            "logit": round(logit, 4), "probabilite": round(1 / (1 + math.exp(-logit)), 4)}
