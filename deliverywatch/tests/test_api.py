"""L'API : codes de réponse, clés, rôles, journal et surveillance."""
import json

import httpx
import pytest
from conftest import ADMIN, CLE

from deliverywatch.api.main import app, etat, get_embed, get_llm_incident, get_llm_reponse
from deliverywatch.client import Client, ErreurAPI, vers_json
from deliverywatch.config import get_settings


def test_health_est_public(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["modele_charge"] and r.json()["index_charge"]


def test_predict(client, commande):
    r = client.post("/v1/predict", json=commande, headers=CLE)
    assert r.status_code == 200
    d = r.json()
    assert 0 <= d["probabilite_retard"] <= 1 and d["alerte"] == (d["niveau"] == "alerte")
    assert (d["niveau"] != "aucun") == (d["probabilite_retard"] >= d["seuil"])


@pytest.mark.parametrize("route", ["predict", "predict/lot", "explain", "retour", "incident", "question", "reindex"])
@pytest.mark.parametrize("entetes", [{}, {"X-API-Key": "fausse"}, {"X-API-Key": "é".encode()}])
def test_sans_bonne_cle_401(client, route, entetes):
    assert client.post(f"/v1/{route}", json={}, headers=entetes).status_code == 401


@pytest.mark.parametrize("changement", [
    {"prix_total": -1}, {"prix_total": "cher"}, {"distance_km": 50_000}, {"etat_client": "XX"}, {"inconnu": 1},
    {"vendeur_taux_retard": 1.5}, {"date_estimee": "2018-07-01"}, {"date_expedition": "2018-12-01"},
    {"date_du_jour": "2018-01-01"}, {"limite_expedition": "2017-01-01"}, {"date_achat": "hier"},
])
def test_donnee_invalide_422(client, commande, changement):
    assert client.post("/v1/predict", json=commande | changement, headers=CLE).status_code == 422


def test_le_jour_du_score_est_obligatoire(client, commande):
    del commande["date_du_jour"]
    assert client.post("/v1/predict", json=commande, headers=CLE).status_code == 422


def test_champ_manquant_422_et_route_inconnue_404(client, commande):
    del commande["prix_total"]
    assert client.post("/v1/predict", json=commande, headers=CLE).status_code == 422
    assert client.post("/v1/predictt", json=commande, headers=CLE).status_code == 404


def test_un_responsable_n_a_pas_les_droits_admin_403(client):
    assert client.get("/stats", headers=CLE).status_code == 403
    assert client.post("/v1/reindex", headers=CLE).status_code == 403
    assert client.get("/stats").status_code == 401
    r = client.post("/v1/reindex", headers=ADMIN)
    assert r.status_code == 200 and r.json()["phrases_retirees"]


def test_sans_modele_ni_index_503(client, commande, monkeypatch):
    monkeypatch.setitem(etat, "predictor", None)
    monkeypatch.setitem(etat, "index", None)
    assert client.post("/v1/predict", json=commande, headers=CLE).status_code == 503
    assert client.post("/v1/question", json={"question": "colis perdu ?"}, headers=CLE).status_code == 503
    assert client.get("/health").json()["modele_charge"] is False


def test_lot_vide_ou_trop_grand_422(client, commande):
    assert client.post("/v1/predict/lot", json={"commandes": []}, headers=CLE).status_code == 422
    assert client.post("/v1/predict/lot", json={"commandes": [commande] * 501}, headers=CLE).status_code == 422


def test_explain_et_date_depassee(client, commande):
    assert client.post("/v1/explain", json=commande, headers=CLE).json()["contributions"]
    r = client.post("/v1/explain", json=commande | {"date_du_jour": "2018-08-20"}, headers=CLE)
    assert r.status_code == 422


def test_le_retour_du_responsable_est_garde(client):
    corps = {"commande": "abc123", "action": "relancer_transporteur", "alerte_utile": False}
    assert client.post("/v1/retour", json=corps, headers=CLE).status_code == 201
    assert json.loads(get_settings().retours_log.read_text(encoding="utf-8").splitlines()[-1])["alerte_utile"] is False
    assert client.post("/v1/retour", json=corps | {"action": "sanctionner"}, headers=CLE).status_code == 422


def test_incident_valide_puis_llm_qui_repond_n_importe_quoi_502(client):
    app.dependency_overrides[get_llm_incident] = lambda: lambda c: '{"type":"retard","numero_commande":"A12","urgence":2}'
    r = client.post("/v1/incident", json={"message": "A12 pas reçu"}, headers=CLE)
    assert r.json() == {"type": "retard", "numero_commande": "A12", "urgence": 2}
    app.dependency_overrides[get_llm_incident] = lambda: lambda c: "désolé"
    assert client.post("/v1/incident", json={"message": "A12 pas reçu"}, headers=CLE).status_code == 502
    assert client.post("/v1/incident", json={"message": "x" * 1001}, headers=CLE).status_code == 422


def test_ollama_arrete_donne_503_et_les_predictions_continuent(client, commande):
    def panne(_):
        raise httpx.ConnectError("refusé")
    app.dependency_overrides[get_embed] = lambda: panne
    assert client.post("/v1/question", json={"question": "colis perdu ?"}, headers=CLE).status_code == 503
    assert client.post("/v1/predict", json=commande, headers=CLE).status_code == 200


def test_question_avec_sources(client):
    reponse = '{"reponse": "Ouvrir une enquête.", "sources": ["procedure_colis_perdu.md", "invente.md"]}'
    app.dependency_overrides[get_llm_reponse] = lambda: lambda c: reponse
    r = client.post("/v1/question", headers=CLE,
                    json={"question": "colis considéré comme perdu enquête chez le transporteur suivi"})
    assert r.json()["sources"] == ["procedure_colis_perdu.md"]


def test_cors_n_accepte_que_les_origines_prevues(client):
    for origine, attendu in (("http://localhost:5500", True), ("http://autre-site.test", False)):
        r = client.get("/health", headers={"Origin": origine})
        assert ("access-control-allow-origin" in r.headers) is attendu


def test_client_python(client, commande):
    api = Client(cle="cle-test", http=client)
    assert api.sante()["statut"] == "ok"
    assert len(api.predire_lot([commande] * 501)) == 501              # plus que la limite : deux paquets
    with pytest.raises(ErreurAPI) as e:
        Client(cle="fausse", http=client).predire(commande)
    assert e.value.code == 401


def test_les_commandes_du_tableau_de_bord_passent_la_validation(client):
    import pandas as pd
    lignes = pd.read_csv(get_settings().en_cours_path).to_dict("records")
    assert len(Client(cle="cle-test", http=client).predire_lot([vers_json(x) for x in lignes])) == len(lignes)


def test_compteurs():
    from deliverywatch.monitoring import Compteurs
    c = Compteurs()
    assert c.resume()["duree_p95_ms"] == 0
    for ms in range(1, 101):
        c.ajouter(500 if ms == 100 else 200, ms)
    r = c.resume()
    assert (r["requetes"], r["erreurs"], r["duree_p95_ms"], r["duree_max_ms"]) == (100, 1, 95, 100)


def test_derive(client, commande, capsys):
    import pandas as pd

    from deliverywatch.data import charger
    from deliverywatch.drift import main
    journal = get_settings().predictions_log
    journal.unlink(missing_ok=True)
    assert main([]) == 2                                              # pas assez de prédictions
    api = Client(cle="cle-test", http=client)
    df = charger(get_settings()).sample(150, random_state=0)
    df["limite_expedition"] = df.date_achat + pd.to_timedelta(df.delai_expedition_jours, unit="D")
    df["date_expedition"], df["date_du_jour"] = None, df.date_achat
    normales = [vers_json(x) for x in df.to_dict("records")]
    api.predire_lot(normales)
    assert main([]) == 0
    api.predire_lot([c | {"distance_km": 4500} for c in normales[:40]])
    assert main(["--last", "40"]) == 1 and "DÉRIVE" in capsys.readouterr().out
