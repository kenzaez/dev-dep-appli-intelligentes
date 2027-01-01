"""Charger le modèle et prédire pour une commande, telle que l'API la reçoit."""
import json
from dataclasses import dataclass

import joblib
import pandas as pd

from deliverywatch.config import Settings
from deliverywatch.data import ajouter_etat
from deliverywatch.explain import contributions


def tableau(commandes: list[dict]) -> pd.DataFrame:
    """Les variables du modèle, calculées comme à l'entraînement (mêmes noms, mêmes règles)."""
    df = pd.DataFrame(commandes)
    for c in ("date_achat", "date_estimee", "limite_expedition", "date_du_jour", "date_expedition"):
        df[c] = pd.to_datetime(df[c]) if c in df else pd.NaT
    achat = df.date_achat.dt.normalize()
    df["delai_estime_jours"] = (df.date_estimee.dt.normalize() - achat).dt.days
    df["delai_expedition_jours"] = (df.limite_expedition.dt.normalize() - achat).dt.days
    df["jour_semaine"] = achat.dt.dayofweek
    for c in ("poids_g", "volume_cm3", "distance_km"):
        df[c] = df[c].astype(float)              # None devient NaN : LightGBM sait le gérer
    return df


@dataclass
class Predictor:
    modeles: dict[str, object]
    moments: dict[str, dict]
    version: str

    @classmethod
    def load(cls, s: Settings) -> "Predictor":
        """Lève FileNotFoundError si les modèles n'ont pas encore été entraînés."""
        info = json.loads((s.models_dir / "model_info.json").read_text(encoding="utf-8"))
        modeles = {m: joblib.load(s.models_dir / f"{m}.joblib") for m in info["moments"]}
        return cls(modeles, info["moments"], info["version"])

    def _reponse(self, proba: float, moment: str, seuil: float | None, peut_alerter: bool = True) -> dict:
        """Au-dessus du seuil : une alerte dans les derniers jours, « à surveiller » avant (ADR 010)."""
        depasse = seuil is None or proba >= seuil
        niveau = ("alerte" if peut_alerter else "a_surveiller") if depasse else "aucun"
        return {"probabilite_retard": round(float(proba), 4), "niveau": niveau, "alerte": niveau == "alerte",
                "seuil": seuil, "moment": moment, "version_modele": self.version}

    def predire(self, commandes: list[dict]) -> list[dict]:
        """Une réponse par commande, dans le même ordre. Une date dépassée est une règle, sans modèle."""
        df = tableau(commandes)
        reponses: list[dict | None] = [None] * len(df)
        depassee = df.date_du_jour > df.date_estimee
        for i in df.index[depassee]:                       # règle simple : la date est passée, inutile de prédire
            reponses[i] = self._reponse(1.0, "date_depassee", None)
        lignes = df[~depassee]
        if not lignes.empty:
            lignes, m = ajouter_etat(lignes, lignes.date_du_jour.dt.normalize()), self.moments["suivi"]
            for i, p in zip(lignes.index, self.modeles["suivi"].predict_proba(lignes[m["variables"]])[:, 1], strict=True):
                proche = lignes.jours_restants[i] <= m["alerte"]["jours"]
                reponses[i] = self._reponse(p, "suivi", m["alerte"]["seuil"] if proche else m["seuil"], bool(proche))
        return reponses

    def expliquer(self, commande: dict) -> dict:
        """La probabilité et ce que chaque variable y ajoute."""
        df = tableau([commande])
        if df.date_du_jour[0] > df.date_estimee[0]:
            raise ValueError("La date promise est dépassée : c'est une règle, pas le modèle")
        X = ajouter_etat(df, df.date_du_jour.dt.normalize())[self.moments["suivi"]["variables"]]
        valeurs = {k: (None if pd.isna(v) else v.item() if hasattr(v, "item") else v) for k, v in X.iloc[0].items()}
        return contributions(self.modeles["suivi"], X) | {"moment": "suivi", "valeurs": valeurs}
