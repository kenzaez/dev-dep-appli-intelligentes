"""Le modèle : le coût, le seuil, la qualité minimale, les explications et le comportement."""
import numpy as np
import pytest

from deliverywatch.config import ALERTE, SEUILS_FIXES, VARIABLES
from deliverywatch.evaluation import cout, matrice_confusion, meilleur_seuil, mesurer, seuil_pour_precision, seuil_theorique

Y, P = [1, 1, 0, 0, 0], [0.9, 0.3, 0.6, 0.2, 0.1]


def test_matrice_et_cout():
    m = matrice_confusion(Y, P, 0.5)
    assert m == {"vp": 1, "fp": 1, "fn": 1, "vn": 2}
    assert cout(m, 8, 1) == 9


def test_l_alerte_commence_au_seuil():
    assert matrice_confusion([1, 1, 1], [0.49, 0.50, 0.51], 0.5)["vp"] == 2


def test_un_retard_plus_cher_fait_baisser_le_seuil():
    assert meilleur_seuil(Y, P, 8, 1) <= 0.3 < meilleur_seuil(Y, P, 1, 8)
    assert seuil_theorique(8, 1) == pytest.approx(1 / 9)


def test_sans_alerte_les_mesures_valent_zero():
    m = mesurer(Y, [0.0] * 5, 0.5, 8, 1)
    assert m["rappel"] == m["precision"] == m["f1"] == 0


def test_seuil_pour_une_precision_demandee():
    assert seuil_pour_precision(Y, P, 1.0) == pytest.approx(0.61)
    assert seuil_pour_precision([0, 0], [0.5, 0.6], 0.4) is None


def test_le_suivi_fait_mieux_que_les_baselines(bilan):
    b = bilan["suivi"]
    r = b["test"][b["retenu"]]
    assert r["pr_auc"] > b["test"]["jamais_alerter"]["pr_auc"] * 1.5
    assert r["cout"] < min(b["test"]["jamais_alerter"]["cout"], b["test"]["toujours_alerter"]["cout"])


def test_le_seuil_decide_est_celui_du_modele_livre(bilan, modele):
    for moment in VARIABLES:
        attendu = SEUILS_FIXES.get(moment, bilan[moment]["seuil_moins_cher"])
        assert modele.moments[moment]["seuil"] == attendu == bilan[moment]["test"][bilan[moment]["retenu"]]["seuil"]


def test_tous_les_modeles_sont_mesures_sur_le_meme_test(bilan):
    for moment in VARIABLES:
        effectifs = {m["vp"] + m["fp"] + m["fn"] + m["vn"] for m in bilan[moment]["test"].values()}
        assert effectifs == {bilan[moment]["n_test"]}


def test_les_contributions_redonnent_la_probabilite(modele, commande):
    e = modele.expliquer(commande)
    assert e["base"] + sum(e["contributions"].values()) == pytest.approx(e["logit"], abs=0.01)
    assert e["probabilite"] == pytest.approx(modele.predire([commande])[0]["probabilite_retard"], abs=0.001)
    assert set(e["contributions"]) == set(VARIABLES["suivi"])


def test_l_ordre_des_champs_ne_change_rien(modele, commande):
    assert modele.predire([commande]) == modele.predire([dict(reversed(commande.items()))])


def test_un_lot_donne_les_memes_reponses_qu_une_par_une(modele, commande):
    lot = [commande, commande | {"date_du_jour": "2018-08-01"}, commande | {"date_du_jour": "2018-08-10"}]
    assert modele.predire(lot) == [modele.predire([c])[0] for c in lot]
    assert [r["moment"] for r in modele.predire(lot)] == ["suivi", "suivi", "date_depassee"]


def test_un_colis_pas_encore_parti_est_plus_risque(modele, commande):
    proche = commande | {"date_du_jour": "2018-08-01"}
    pas_parti, parti = modele.predire([proche, proche | {"date_expedition": "2018-07-12"}])
    assert pas_parti["probabilite_retard"] > parti["probabilite_retard"]


@pytest.mark.parametrize("jour, seuil, niveau", [
    ("2018-07-10", None, "a_surveiller"), ("2018-07-28", None, "a_surveiller"),            # 6 jours avant la date promise
    ("2018-07-29", ALERTE["seuil"], "alerte"), ("2018-08-03", ALERTE["seuil"], "alerte"),     # 5 jours, puis le jour même
])
def test_la_vraie_alerte_attend_les_derniers_jours(modele, commande, monkeypatch, jour, seuil, niveau):
    seuil = seuil or modele.moments["suivi"]["seuil"]

    class Fixe:
        def __init__(self, p): self.p = p
        def predict_proba(self, X): return np.tile([1 - self.p, self.p], (len(X), 1))
    for p, attendu in ((seuil - 0.01, "aucun"), (seuil, niveau), (seuil + 0.01, niveau)):
        monkeypatch.setitem(modele.modeles, "suivi", Fixe(p))
        r = modele.predire([commande | {"date_du_jour": jour}])[0]
        assert (r["niveau"], r["alerte"], r["seuil"]) == (attendu, attendu == "alerte", seuil)


def test_date_depassee_est_une_regle_sans_modele(modele, commande):
    r = modele.predire([commande | {"date_du_jour": "2018-08-04"}])[0]
    assert r["alerte"] and r["moment"] == "date_depassee" and r["seuil"] is None
    with pytest.raises(ValueError):
        modele.expliquer(commande | {"date_du_jour": "2018-08-04"})


def test_valeurs_manquantes_et_categorie_inconnue_sont_acceptees(modele, commande):
    r = modele.predire([commande | {"poids_g": None, "volume_cm3": None, "distance_km": None, "categorie": "jamais_vue"}])[0]
    assert 0 <= r["probabilite_retard"] <= 1


def test_chaque_entrainement_est_un_run_mlflow(bilan):
    import mlflow
    runs = mlflow.search_runs(experiment_names=["deliverywatch"])
    assert len(runs) >= 4 and runs["params.donnees_md5"].nunique() == 1


def test_la_commande_du_terminal(bilan, commande, tmp_path, capsys):
    import json

    from deliverywatch.cli import main
    f = tmp_path / "c.json"
    f.write_text(json.dumps(commande), encoding="utf-8")
    assert main([str(f)]) == 0 and "Probabilité de retard" in capsys.readouterr().out
    f.write_text("{}", encoding="utf-8")
    assert main([str(f)]) == 1 and main([]) == 2
