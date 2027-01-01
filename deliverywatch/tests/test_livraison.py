"""La livraison : paquet, Docker, CI, secrets et fiche du modèle."""
import importlib.metadata
import subprocess
from pathlib import Path

import pytest

import deliverywatch

RACINE = Path(__file__).resolve().parent.parent


def lire(nom):
    return (RACINE / nom).read_text(encoding="utf-8")


def test_le_paquet_est_installe_avec_sa_commande():
    assert importlib.metadata.version("deliverywatch") == deliverywatch.__version__
    assert "deliverywatch-predict" in {e.name for e in importlib.metadata.entry_points(group="console_scripts")}


def test_rien_de_secret_ni_de_lourd_dans_l_image():
    ignores = lire(".dockerignore").splitlines()
    assert {".env", "data/", "models/", ".venv/"} <= set(ignores)
    assert "USER" in lire("Dockerfile")                       # l'application ne tourne pas en administrateur


def test_l_image_a_les_memes_versions_que_l_entrainement():
    def versions(nom):
        return dict(ligne.split("==") for ligne in lire(nom).splitlines() if "==" in ligne)
    image, entrainement = versions("requirements-docker.txt"), versions("requirements.txt")
    assert image and all(entrainement[k] == v for k, v in image.items())


def test_le_modele_est_monte_en_lecture_seule():
    for nom in ("compose.yaml", "deploy/compose.yaml"):
        assert "./models:/app/models:ro" in lire(nom)


def test_env_n_est_pas_suivi_par_git():
    try:
        r = subprocess.run(["git", "ls-files", ".env", "data", "models"], cwd=RACINE, capture_output=True, text=True)
    except FileNotFoundError:
        pytest.skip("git absent")
    assert not [f for f in r.stdout.split() if not f.endswith((".dvc", ".gitkeep", ".gitignore"))]


def test_la_fiche_du_modele_est_complete():
    fiche = lire("docs/model_card.md")
    for partie in ("Usage prévu", "Usages interdits", "Données", "Performances", "Seuil", "Limites"):
        assert partie in fiche
    assert "[à compléter]" not in fiche
