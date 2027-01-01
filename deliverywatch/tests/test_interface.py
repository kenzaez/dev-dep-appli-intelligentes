"""Le tableau de bord, lancé sans navigateur, avec l'API de test à la place du réseau."""
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")


@pytest.fixture
def ouvrir(client, monkeypatch):
    def _ouvrir(cle="cle-test", http=client):
        monkeypatch.setattr("deliverywatch.client.httpx.Client", lambda **k: http)
        at = AppTest.from_file(APP, default_timeout=60).run()
        return at.sidebar.text_input[1].set_value(cle).run() if cle else at
    return _ouvrir


def test_les_alertes_sont_triees_par_risque(ouvrir):
    at = ouvrir()
    assert not at.exception
    at.selectbox[0].set_value("Toutes").run()
    risques = list(at.dataframe[0].value["Risque"])
    assert risques and risques == sorted(risques, reverse=True)


def test_la_liste_du_jour_est_la_vue_par_defaut(ouvrir, monkeypatch):
    import pandas as pd
    monkeypatch.setattr("deliverywatch.config.LISTE_TAILLE", 5)
    at = ouvrir()
    assert not at.exception and at.selectbox[0].value == "Liste du jour"
    liste = at.dataframe[0].value
    at.selectbox[0].set_value("Toutes").run()
    toutes = at.dataframe[0].value
    jour = pd.Timestamp("2018-08-01")
    a_temps = toutes[(pd.to_datetime(toutes["Date promise"]) - jour).dt.days >= 3]
    assert len(liste) == min(5, len(a_temps)) > 0
    assert list(liste["Risque"]) == list(a_temps["Risque"].head(5))


def test_alertes_et_a_surveiller_sont_separees(ouvrir):
    at = ouvrir()
    nombres = {m.label: int(m.value) for m in at.metric if m.label in ("Alertes", "À surveiller")}
    for vue, n in nombres.items():
        at.selectbox[0].set_value(vue).run()
        niveaux = list(at.dataframe[0].value["Niveau"]) if n else []
        assert not at.exception and len(niveaux) == n and all(vue[:-1] in x for x in niveaux)
    assert sum(nombres.values()) > 0


def test_enregistrer_une_decision(ouvrir):
    at = ouvrir()
    at.selectbox[0].set_value("Toutes").run()
    next(b for b in at.button if b.label == "Enregistrer").click().run()
    assert not at.exception and any("Décision enregistrée" in s.value for s in at.success)


def test_messages_clairs(ouvrir):
    def panne(_):
        raise httpx.ConnectError("refusé")
    http = httpx.Client(base_url="http://x", transport=httpx.MockTransport(panne))      # avant le remplacement
    at = ouvrir(http=http)
    assert not at.exception and any("injoignable" in e.value for e in at.error)
    assert any("clé API" in i.value for i in ouvrir(cle=None).info)
    assert any("Clé API" in w.value for w in ouvrir(cle="fausse").warning)


@pytest.mark.parametrize("variable", ["distance_km", "poids_g", "etat_client", "vendeur_taux_retard"])
def test_les_graphiques_supportent_les_valeurs_absentes(ouvrir, monkeypatch, tmp_path, variable):
    import pandas as pd

    from deliverywatch.config import get_settings
    df = pd.read_csv(get_settings().commandes_path)
    df.loc[:20, ["distance_km", "poids_g"]] = None               # comme dans les vraies données
    df.to_csv(tmp_path / "commandes.csv", index=False)
    monkeypatch.setenv("DW_DATA_DIR", str(tmp_path))
    at = ouvrir()
    next(s for s in at.selectbox if s.label == "Variable").set_value(variable).run()
    assert not at.exception
