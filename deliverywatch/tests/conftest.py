"""Données inventées, modèles entraînés une fois, faux LLM : aucun test n'a besoin d'Internet ni d'Ollama."""
import os

import numpy as np
import pytest

CLE, ADMIN = {"X-API-Key": "cle-test"}, {"X-API-Key": "cle-admin"}


@pytest.fixture(scope="session", autouse=True)
def projet(tmp_path_factory):
    """Un projet complet dans un dossier temporaire : rien n'est écrit dans data/, models/ ou logs/."""
    d = tmp_path_factory.mktemp("dw")
    variables = {"DW_DATA_DIR": d / "data", "DW_MODELS_DIR": d / "models", "DW_LOG_DIR": d / "logs",
                 "DW_INDEX_DIR": d / "index", "DW_API_KEY": "cle-test", "DW_ADMIN_KEY": "cle-admin",
                 "MLFLOW_TRACKING_URI": f"sqlite:///{(d / 'mlflow.db').as_posix()}"}
    avant = {k: os.environ.get(k) for k in [*variables, "DW_RAW_DIR"]}
    os.environ.pop("DW_RAW_DIR", None)
    os.environ.update({k: str(v) for k, v in variables.items()})
    ici = os.getcwd()
    os.chdir(d)
    from deliverywatch.config import get_settings
    from deliverywatch.data import ecrire_synthetique, preparer
    ecrire_synthetique(get_settings().raw_dir)
    preparer(get_settings())
    yield d
    os.chdir(ici)
    for k, v in avant.items():
        os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


@pytest.fixture(scope="session")
def bilan(projet):
    from deliverywatch.train import main
    return main()


@pytest.fixture(scope="session")
def modele(bilan):
    from deliverywatch.config import get_settings
    from deliverywatch.predict import Predictor
    return Predictor.load(get_settings())


def faux_embed(textes):
    """Un vecteur par texte : compte les mots, rangés par une empreinte stable. Même mots, vecteurs proches."""
    import zlib
    v = np.full((len(textes), 256), 1e-3)
    for i, t in enumerate(textes):
        for mot in t.lower().replace("?", " ").replace(".", " ").split():
            if len(mot) > 3:
                v[i, zlib.crc32(mot.encode()) % 256] += 1
    return v


@pytest.fixture(scope="session")
def index(projet):
    from deliverywatch.config import get_settings
    from deliverywatch.rag.index import construire_index
    i = construire_index(get_settings().corpus_dir, faux_embed)
    i.enregistrer(get_settings().index_dir)
    return i


@pytest.fixture
def client(bilan, index):
    from fastapi.testclient import TestClient

    from deliverywatch.api.main import app, get_embed
    app.dependency_overrides[get_embed] = lambda: faux_embed
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def commande():
    from deliverywatch.api.schemas import EXEMPLE
    return dict(EXEMPLE)
