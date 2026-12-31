"""La courbe précision / jours : le seuil vient du passé et garde assez de rappel."""
from deliverywatch.courbe import RAPPEL_MIN, choisir_seuil

COUTS = (8, 1)


def test_le_seuil_garde_le_rappel_dans_chaque_periode():
    a = ([1, 1, 0, 0], [0.9, 0.6, 0.5, 0.1])
    b = ([1, 1, 0, 0], [0.8, 0.7, 0.3, 0.2])
    seuil, mesures = choisir_seuil([a, b], COUTS)
    assert 0.5 < seuil <= 0.6 and all(m["rappel"] >= RAPPEL_MIN and m["precision"] == 1 for m in mesures)
