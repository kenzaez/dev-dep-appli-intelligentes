"""Suivi des entraînements avec MLflow. Voir les runs : mlflow ui --backend-store-uri sqlite:///mlflow.db"""
import hashlib
import os
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow

EXPERIENCE = "deliverywatch"


def md5(chemin: Path) -> str:
    """L'empreinte du fichier de données : la même que celle écrite par DVC."""
    h = hashlib.md5()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def enregistrer_run(nom: str, params: dict, metriques: dict, donnees_md5: str, fichiers: list[Path] = ()) -> str:
    """Un entraînement = un run : réglages, version des données, mesures et, pour le modèle retenu, ses fichiers."""
    if not os.getenv("MLFLOW_TRACKING_URI"):
        mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment(EXPERIENCE)
    with mlflow.start_run(run_name=nom) as run:
        mlflow.log_params(params | {"donnees_md5": donnees_md5})
        mlflow.log_metrics({k: float(v) for k, v in metriques.items()})
        for f in fichiers:
            mlflow.log_artifact(str(f))
    return run.info.run_id
