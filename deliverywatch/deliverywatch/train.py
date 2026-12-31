"""Entraîne et compare les modèles, choisit le seuil, mesure sur le test.

Usage : python -m deliverywatch.train

Un seul modèle, « suivi » : chaque jour jusqu'à la livraison, en sachant si le colis est parti.
"""
import json
import sys
from datetime import UTC, datetime

import joblib
import lightgbm
import pandas as pd
import sklearn
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from deliverywatch.config import ALERTE, CATEGORIELLES, SEED, SEUILS_FIXES, TARGET, VARIABLES, Settings, get_settings
from deliverywatch.data import charger, decouper, issues_connues, photos_de_suivi
from deliverywatch.drift import reference
from deliverywatch.evaluation import meilleur_seuil, mesurer, seuil_pour_precision, seuil_theorique
from deliverywatch.explain import importance_permutation
from deliverywatch.tracking import enregistrer_run, md5

JOURS_ENTRAINEMENT = (20, 15, 10, 7, 5, 3, 2, 1)   # les photos qui servent à apprendre
JOUR_REFERENCE = 7                                 # le seuil et les critères se mesurent à J-7
REGLAGES = {
    "regression_logistique": {"C": 1.0},
    "foret_aleatoire": {"n_estimators": 200, "min_samples_leaf": 20},
    "lightgbm": {"n_estimators": 300, "learning_rate": 0.03, "num_leaves": 15, "min_child_samples": 100,
                 "subsample": 0.8, "subsample_freq": 1, "colsample_bytree": 0.7},
}


# La forêt sert de comparaison : elle n'a pas d'explication exacte ici, or chaque score doit être expliqué (EF-03)
EXPLICABLES = ("regression_logistique", "lightgbm")


def construire(nom: str, variables: list[str]) -> Pipeline:
    """Le prétraitement fait partie du modèle : il est appris sur l'entraînement et sauvegardé avec lui."""
    numeriques = [v for v in variables if v not in CATEGORIELLES]
    if nom == "lightgbm":        # gère seul les valeurs manquantes et les catégories
        prep = ColumnTransformer([
            ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=float("nan")), CATEGORIELLES),
            ("num", "passthrough", numeriques)])
        clf = LGBMClassifier(**REGLAGES[nom], random_state=SEED, verbose=-1, n_jobs=-1,
                             categorical_feature=list(range(len(CATEGORIELLES))))
    else:
        num = Pipeline([("vide", SimpleImputer(strategy="median")), ("echelle", StandardScaler())])
        prep = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50), CATEGORIELLES),
            ("num", num, numeriques)])
        clf = (LogisticRegression(**REGLAGES[nom], max_iter=2000) if nom == "regression_logistique"
               else RandomForestClassifier(**REGLAGES[nom], random_state=SEED, n_jobs=-1))
    return Pipeline([("prep", prep), ("clf", clf)])


def score_regle(df):
    """La règle qu'un responsable appliquerait sans modèle : alerter si le colis n'est pas encore parti."""
    return 1.0 - df.expediee


def entrainer(moment: str, train, val, test, s: Settings, donnees_md5: str) -> dict:
    X = VARIABLES[moment]
    couts = (s.cout_retard, s.cout_alerte)
    # À chaque étape, on n'apprend que des commandes dont l'issue était déjà connue
    appris = issues_connues(train, val.date_achat.min().normalize())
    tout = issues_connues(pd.concat([train, val]), test.date_achat.min().normalize())
    appris, tout = (photos_de_suivi(d, JOURS_ENTRAINEMENT) for d in (appris, tout))
    test_alerte = photos_de_suivi(test, (ALERTE["jours"],))
    val, test = (photos_de_suivi(d, (JOUR_REFERENCE,)) for d in (val, test))

    # 1. Comparer et choisir le seuil sur la validation, jamais sur le test
    comparaison, seuil_040 = {}, {}
    for nom in REGLAGES:
        m = construire(nom, X).fit(appris[X], appris[TARGET])
        proba = m.predict_proba(val[X])[:, 1]
        comparaison[nom] = mesurer(val[TARGET], proba, meilleur_seuil(val[TARGET], proba, *couts), *couts)
        seuil_040[nom] = seuil_pour_precision(val[TARGET], proba, 0.40)
        enregistrer_run(f"{moment}-{nom}", {"moment": moment, "modele": nom, **REGLAGES[nom],
                                            "n_train": len(appris)}, comparaison[nom], donnees_md5)
        print(f"  {moment:<11}{nom:<23} PR AUC {comparaison[nom]['pr_auc']:.3f}  coût {comparaison[nom]['cout']:.0f}")
    retenu = max(EXPLICABLES, key=lambda n: comparaison[n]["pr_auc"])
    seuil = SEUILS_FIXES.get(moment, comparaison[retenu]["seuil"])      # ADR 009

    # Réapprendre avec les mois de validation : le modèle livré connaît le passé le plus récent
    modeles = {nom: construire(nom, X).fit(tout[X], tout[TARGET]) for nom in REGLAGES}
    modele = modeles[retenu]

    # 2. Mesurer sur le test, avec les seuils choisis sur la validation
    y = test[TARGET]
    resultats = {"jamais_alerter": mesurer(y, [0.0] * len(y), 0.5, *couts),
                 "toujours_alerter": mesurer(y, [1.0] * len(y), 0.5, *couts)}
    regle_val = score_regle(val)
    resultats["regle_simple"] = mesurer(y, score_regle(test),
                                        meilleur_seuil(val[TARGET], regle_val, *couts), *couts)
    for nom, m in modeles.items():
        resultats[nom] = mesurer(y, m.predict_proba(test[X])[:, 1],
                                 seuil if nom == retenu else comparaison[nom]["seuil"], *couts)

    # Le critère CA-01 : le meilleur rappel avec une précision d'au moins 0,40 (seuil pris sur la validation)
    s40 = seuil_040[retenu]
    proba = modele.predict_proba(test[X])[:, 1]
    # La vraie alerte, mesurée le premier jour où elle peut sonner (ADR 010)
    alerte = mesurer(test_alerte[TARGET], modele.predict_proba(test_alerte[X])[:, 1], ALERTE["seuil"], *couts)
    return {
        "modele": modele, "retenu": retenu, "seuil": seuil,
        "bilan": {
            "alerte": alerte,
            "retenu": retenu, "seuil": seuil, "seuil_moins_cher": comparaison[retenu]["seuil"],
            "seuil_theorique": round(seuil_theorique(*couts), 3),
            "n_train": len(tout), "n_validation": len(val), "n_test": len(test),
            "taux_retard_test": round(float(y.mean()), 4), "probabilite_moyenne_test": round(float(proba.mean()), 4),
            "validation": comparaison, "test": resultats,
            "point_precision_040": mesurer(y, proba, s40, *couts) if s40 is not None else None,
            "importance": importance_permutation(modele, test[X], y),
        },
    }


def main() -> dict:
    s = get_settings()
    train, val, test = decouper(charger(s))
    empreinte = md5(s.commandes_path)
    s.models_dir.mkdir(parents=True, exist_ok=True)
    version = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    info = {"version": version, "donnees_md5": empreinte, "sklearn": sklearn.__version__,
            "lightgbm": lightgbm.__version__, "couts": {"retard": s.cout_retard, "alerte": s.cout_alerte},
            "jour_reference": JOUR_REFERENCE, "moments": {}}
    bilan = {"decoupage": {n: {"commandes": len(d), "debut": str(d.date_achat.min().date()),
                               "fin": str(d.date_achat.max().date()), "taux_retard": round(float(d[TARGET].mean()), 4)}
                           for n, d in (("entrainement", train), ("validation", val), ("test", test))}}
    for moment in VARIABLES:
        r = entrainer(moment, train, val, test, s, empreinte)
        fichier = s.models_dir / f"{moment}.joblib"
        joblib.dump(r["modele"], fichier)
        info["moments"][moment] = {"modele": r["retenu"], "seuil": r["seuil"], "variables": VARIABLES[moment],
                                   "alerte": ALERTE}
        bilan[moment] = r["bilan"]
        mesures = r["bilan"]["test"][r["retenu"]]
        enregistrer_run(f"{moment}-retenu", {"moment": moment, "modele": r["retenu"], "seuil": r["seuil"]},
                        {f"test_{k}": v for k, v in mesures.items()}, empreinte, [fichier])
        print(f"{moment} : {r['retenu']}, seuil {r['seuil']} -> test : rappel {mesures['rappel']}, "
              f"précision {mesures['precision']}, coût {mesures['cout']:.0f}")
    (s.models_dir / "model_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    (s.models_dir / "reference.json").write_text(json.dumps(reference(pd.concat([train, val])), indent=2), encoding="utf-8")
    (s.models_dir / "metrics.json").write_text(json.dumps(bilan, indent=2, ensure_ascii=False), encoding="utf-8")
    return bilan


if __name__ == "__main__":
    main()
    sys.exit(0)
