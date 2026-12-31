"""Rejouer le passé : chaque période est prédite par un modèle qui ne connaît que ce qui la précède.

Usage : python -m deliverywatch.backtest

Sert à choisir les variables sans regarder le jeu de test : toutes les périodes finissent avant lui.
"""
import json
import sys

import pandas as pd
from sklearn.metrics import average_precision_score

from deliverywatch.config import (
    ALERTE,
    LISTE_JOURS_MIN,
    LISTE_TAILLE,
    SEUILS_FIXES,
    TARGET,
    VARIABLES,
    VARIABLES_ECARTEES,
    get_settings,
)
from deliverywatch.data import JOUR, ajouter_etat, charger, decouper, issues_connues, photos_de_suivi
from deliverywatch.evaluation import cout, matrice_confusion, mesurer, seuil_theorique
from deliverywatch.train import JOUR_REFERENCE, JOURS_ENTRAINEMENT, construire

DEBUTS = ["2017-11-01", "2017-12-15", "2018-02-01", "2018-03-15", "2018-05-01"]


def liste_du_jour(modele, variables: list[str], passe: pd.DataFrame, debut, fin) -> dict:
    """Chaque matin de la période, les commandes les plus risquées parmi celles en cours. Chaque commande compte une fois."""
    en_cours = []
    for jour in pd.date_range(debut, fin - JOUR):
        a = passe[(passe.date_achat < jour) & (passe.date_livraison >= jour)
                  & (passe.date_estimee >= jour + LISTE_JOURS_MIN * JOUR)]
        en_cours.append(ajouter_etat(a, pd.Series(jour, index=a.index)).assign(jour=jour))
    tout = pd.concat(en_cours)
    tout["p"] = modele.predict_proba(tout[variables])[:, 1]
    liste = tout.sort_values("p", ascending=False).groupby("jour").head(LISTE_TAILLE).drop_duplicates("order_id")
    retards = tout[tout[TARGET] == 1].order_id.nunique()
    return {"liste_precision": round(float(liste[TARGET].mean()), 3),
            "liste_rappel": round(float(liste[TARGET].sum() / retards), 3),
            "liste_nouvelles_par_jour": round(len(liste) / tout.jour.nunique(), 1)}


def main() -> list[dict]:
    s = get_settings()
    couts = (s.cout_retard, s.cout_alerte)
    seuil = seuil_theorique(*couts)
    train, val, test = decouper(charger(s))
    passe = pd.concat([train, val])
    bornes = [pd.Timestamp(d) for d in DEBUTS] + [test.date_achat.min().normalize()]
    lignes = []
    for moment, variables in VARIABLES.items():
        for debut, fin in zip(bornes, bornes[1:], strict=False):
            appris = issues_connues(passe, debut)
            vus = passe[(passe.date_achat >= debut) & (passe.date_achat < fin)]
            proches = photos_de_suivi(vus, (ALERTE["jours"],))
            appris, vus = photos_de_suivi(appris, JOURS_ENTRAINEMENT), photos_de_suivi(vus, (JOUR_REFERENCE,))
            y = vus[TARGET]
            ligne = {"moment": moment, "debut": str(debut.date()), "commandes": len(vus),
                     "taux_retard": round(float(y.mean()), 3),
                     "cout_jamais": float(y.sum() * s.cout_retard), "cout_toujours": float((y == 0).sum() * s.cout_alerte),
                     "cout_regle": cout(matrice_confusion(y, 1 - vus.expediee, 0.5), *couts)}
            for nom, X in (("retenues", variables), ("toutes", variables + VARIABLES_ECARTEES)):
                modele = construire("lightgbm", X).fit(appris[X], appris[TARGET])
                proba = modele.predict_proba(vus[X])[:, 1]
                if nom == "retenues":
                    ligne |= liste_du_jour(modele, X, passe, debut, fin)
                    m = mesurer(y, proba, SEUILS_FIXES["suivi"], *couts)
                    ligne |= {f"surveiller_{k}": m[k] for k in ("precision", "rappel", "cout")}
                    m = mesurer(proches[TARGET], modele.predict_proba(proches[X])[:, 1], ALERTE["seuil"], *couts)
                    ligne |= {f"alerte_{k}": m[k] for k in ("precision", "rappel", "cout")}
                ligne[f"cout_{nom}"] = cout(matrice_confusion(y, proba, seuil), *couts)
                ligne[f"pr_auc_{nom}"] = round(float(average_precision_score(y, proba)), 3)
            lignes.append(ligne)
            print(ligne)
    s.models_dir.mkdir(parents=True, exist_ok=True)
    (s.models_dir / "backtest.json").write_text(json.dumps(lignes, indent=2), encoding="utf-8")
    return lignes


if __name__ == "__main__":
    main()
    sys.exit(0)
