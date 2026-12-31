"""Que gagne-t-on à attendre ? Précision et rappel de l'alerte, de 7 jours à 1 jour avant la date promise.

Usage : python -m deliverywatch.courbe

Le seuil de chaque jour est choisi sur les périodes passées. Tous les jours sont publiés, pas seulement le meilleur.
"""
import json
import sys

import joblib
import numpy as np
import pandas as pd

from deliverywatch.backtest import DEBUTS
from deliverywatch.config import TARGET, VARIABLES, get_settings
from deliverywatch.data import charger, decouper, issues_connues, photos_de_suivi
from deliverywatch.evaluation import SEUILS, mesurer
from deliverywatch.train import JOURS_ENTRAINEMENT, construire

JOURS = (7, 6, 5, 4, 3, 2, 1)
RAPPEL_MIN = 0.60


def choisir_seuil(periodes: list[tuple], couts: tuple) -> tuple[float, list[dict]]:
    """Le seuil dont la pire période a la meilleure précision, si chaque période garde assez de rappel."""
    essais = [(s, [mesurer(y, p, s, *couts) for y, p in periodes]) for s in SEUILS]
    valides = [e for e in essais if all(m["rappel"] >= RAPPEL_MIN for m in e[1])]
    return max(valides, key=lambda e: min(m["precision"] for m in e[1])) if valides else essais[0]


def main() -> list[dict]:
    s = get_settings()
    couts, X = (s.cout_retard, s.cout_alerte), VARIABLES["suivi"]
    train, val, test = decouper(charger(s))
    passe = pd.concat([train, val])
    bornes = [pd.Timestamp(d) for d in DEBUTS] + [test.date_achat.min().normalize()]
    periodes: dict[int, list] = {n: [] for n in JOURS}
    for debut, fin in zip(bornes, bornes[1:], strict=False):
        appris = photos_de_suivi(issues_connues(passe, debut), JOURS_ENTRAINEMENT)
        modele = construire("lightgbm", X).fit(appris[X], appris[TARGET])
        for n in JOURS:
            vus = photos_de_suivi(passe[(passe.date_achat >= debut) & (passe.date_achat < fin)], (n,))
            periodes[n].append((vus[TARGET], modele.predict_proba(vus[X])[:, 1]))
    livre, lignes = joblib.load(s.models_dir / "suivi.joblib"), []
    for n in JOURS:
        seuil, mesures = choisir_seuil(periodes[n], couts)
        vus = photos_de_suivi(test, (n,))
        m = mesurer(vus[TARGET], livre.predict_proba(vus[X])[:, 1], seuil, *couts)
        lignes.append({"jours_avant": n, "seuil": seuil, "en_cours": len(vus),
                       "precision_tout_alerter": round(float(vus[TARGET].mean()), 3),
                       "precision": m["precision"], "rappel": m["rappel"], "alertes": m["vp"] + m["fp"], "justes": m["vp"],
                       "passe_precision": round(float(np.mean([x["precision"] for x in mesures])), 3),
                       "passe_rappel": round(float(np.mean([x["rappel"] for x in mesures])), 3),
                       "passe_tout_alerter": round(float(np.mean([y.mean() for y, _ in periodes[n]])), 3)})
        print(lignes[-1])
    (s.models_dir / "courbe.json").write_text(json.dumps(lignes, indent=2), encoding="utf-8")
    return lignes


if __name__ == "__main__":
    main()
    sys.exit(0)
