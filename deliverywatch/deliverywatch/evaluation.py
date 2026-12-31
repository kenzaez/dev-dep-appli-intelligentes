"""Mesurer un modèle et choisir le seuil d'alerte par le coût (méthode du TP10)."""
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

SEUILS = [s / 100 for s in range(2, 96)]


def matrice_confusion(y, proba, seuil: float) -> dict:
    y, alerte = np.asarray(y), np.asarray(proba) >= seuil
    return {"vp": int((alerte & (y == 1)).sum()), "fp": int((alerte & (y == 0)).sum()),
            "fn": int((~alerte & (y == 1)).sum()), "vn": int((~alerte & (y == 0)).sum())}


def cout(m: dict, cout_retard: float, cout_alerte: float) -> float:
    return m["fn"] * cout_retard + m["fp"] * cout_alerte


def mesurer(y, proba, seuil: float, cout_retard: float, cout_alerte: float) -> dict:
    """Toutes les mesures d'un modèle à un seuil donné. Une division impossible donne 0."""
    m = matrice_confusion(y, proba, seuil)
    vp, fp, fn, vn = m["vp"], m["fp"], m["fn"], m["vn"]
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * rappel * precision / (rappel + precision) if rappel + precision else 0.0
    return {
        "seuil": seuil, "rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3),
        "exactitude": round((vp + vn) / (vp + fp + fn + vn), 3),
        "pr_auc": round(float(average_precision_score(y, proba)), 3),
        "roc_auc": round(float(roc_auc_score(y, proba)), 3),
        "cout": cout(m, cout_retard, cout_alerte), **m,
    }


def meilleur_seuil(y, proba, cout_retard: float, cout_alerte: float) -> float:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(SEUILS, key=lambda s: (cout(matrice_confusion(y, proba, s), cout_retard, cout_alerte), -s))


def seuil_theorique(cout_retard: float, cout_alerte: float) -> float:
    """Le seuil le moins cher si les probabilités du modèle sont bien calibrées."""
    return cout_alerte / (cout_alerte + cout_retard)


def seuil_pour_precision(y, proba, precision_min: float) -> float | None:
    """Le seuil le plus bas (donc le meilleur rappel) qui atteint la précision demandée."""
    for s in SEUILS:
        m = matrice_confusion(y, proba, s)
        if m["vp"] and m["vp"] / (m["vp"] + m["fp"]) >= precision_min:
            return s
    return None
