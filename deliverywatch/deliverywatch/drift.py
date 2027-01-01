"""Dérive : les commandes reçues par l'API ressemblent-elles encore à celles de l'entraînement ?

Usage : python -m deliverywatch.drift             (tout le journal)
        python -m deliverywatch.drift --last 200  (les 200 dernières prédictions seulement)

Écart d'une variable = |moyenne reçue - moyenne d'entraînement| / écart-type d'entraînement.
Code de sortie : 0 pas de dérive, 1 dérive, 2 pas assez de données.
"""
import argparse
import json
import sys

import pandas as pd

from deliverywatch.config import CATEGORIELLES, VARIABLES_COMMANDE, get_settings
from deliverywatch.predict import tableau

ECART_MAX = 0.5
MINIMUM = 30
NUMERIQUES = [v for v in VARIABLES_COMMANDE if v not in CATEGORIELLES]


def reference(df: pd.DataFrame) -> dict:
    """Moyenne et écart-type de chaque variable, gardés avec le modèle : le serveur n'a pas besoin des données."""
    return {v: {"moyenne": float(df[v].mean()), "ecart_type": float(df[v].std())} for v in NUMERIQUES}


def ecarts(recues: pd.DataFrame, ref: dict) -> dict[str, float]:
    return {v: round(abs(recues[v].mean() - r["moyenne"]) / r["ecart_type"], 2)
            for v, r in ref.items() if r["ecart_type"] > 0 and recues[v].notna().any()}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m deliverywatch.drift")
    p.add_argument("--last", type=int, help="ne regarder que les N dernières prédictions")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    lignes = s.predictions_log.read_text(encoding="utf-8").splitlines() if s.predictions_log.exists() else []
    lignes = lignes[-args.last:] if args.last else lignes
    if len(lignes) < MINIMUM:
        print(f"{len(lignes)} prédictions dans le journal : il en faut au moins {MINIMUM}.")
        return 2
    ref = json.loads((s.models_dir / "reference.json").read_text(encoding="utf-8"))
    resultat = ecarts(tableau([json.loads(ligne) for ligne in lignes]), ref)
    print(f"{len(lignes)} commandes reçues, comparées à l'entraînement")
    for v, e in resultat.items():
        print(f"  {v:<24} écart {e:5.2f}   {'DÉRIVE' if e > ECART_MAX else 'ok'}")
    derive = [v for v, e in resultat.items() if e > ECART_MAX]
    print(f"Dérive sur : {', '.join(derive)}. Vérifiez les données, puis réentraînez si besoin." if derive
          else "Pas de dérive.")
    return 1 if derive else 0


if __name__ == "__main__":
    sys.exit(main())
