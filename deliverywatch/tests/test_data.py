"""Les données : la cible, l'absence de fuite du futur et le découpage par date."""
import pandas as pd
import pytest

from deliverywatch.config import TARGET, VARIABLES_COMMANDE, get_settings
from deliverywatch.data import (
    ajouter_cible,
    ajouter_variables,
    charger,
    decouper,
    distance_km,
    issues_connues,
    main,
    photos_de_suivi,
)


def j(texte):
    return pd.Timestamp(texte)


def ligne(achat, estimee, livraison, vendeur="v1", oid="o"):
    return {"order_id": oid, "seller_id": vendeur, "etat_vendeur": "SP", "etat_client": "RJ", "categorie": None,
            "date_achat": j(achat), "date_estimee": j(estimee), "date_livraison": j(livraison),
            "limite_expedition": j(achat) + pd.Timedelta(days=3)}


def test_livree_le_jour_promis_n_est_pas_en_retard():
    df = ajouter_cible(pd.DataFrame([ligne("2018-01-01", "2018-01-10", "2018-01-10 18:00"),
                                     ligne("2018-01-01", "2018-01-10", "2018-01-11 08:00")]))
    assert list(df[TARGET]) == [0, 1]


def test_l_historique_du_vendeur_ignore_le_futur():
    passe = ajouter_cible(pd.DataFrame([
        ligne("2018-01-01", "2018-01-10", "2018-01-08"),        # connue le 8 janvier, à l'heure
        ligne("2018-01-02", "2018-01-10", "2018-02-20"),        # retard connu dès le 11 janvier, avant la livraison
        ligne("2018-01-03", "2018-03-30", "2018-03-01"),        # connue seulement en mars
    ]))
    nouvelles = pd.DataFrame([ligne("2018-01-05", "2018-01-30", None), ligne("2018-01-09", "2018-01-30", None),
                              ligne("2018-01-12", "2018-01-30", None), ligne("2018-04-01", "2018-04-30", None)])
    df = ajouter_variables(nouvelles, passe)
    assert list(df.vendeur_nb_commandes) == [0, 1, 2, 3]
    assert df.vendeur_taux_retard[2] > df.vendeur_taux_retard[1]      # le retard connu fait monter le taux


def test_les_colonnes_attendues_sont_la_et_une_colonne_absente_est_signalee(tmp_path, monkeypatch):
    df = charger(get_settings())
    assert set(VARIABLES_COMMANDE + [TARGET]) <= set(df)
    df.drop(columns="distance_km").to_csv(tmp_path / "commandes.csv", index=False)
    monkeypatch.setenv("DW_DATA_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="distance_km"):
        charger(get_settings())


def test_le_decoupage_suit_le_temps():
    train, val, test = decouper(charger(get_settings()))
    assert train.date_achat.max() < val.date_achat.min() and val.date_achat.max() < test.date_achat.min()
    assert len(train) > len(val) > 0 and len(test) > 0


def test_on_n_apprend_que_des_issues_deja_connues():
    train, val, _ = decouper(charger(get_settings()))
    debut = val.date_achat.min().normalize()
    connues = issues_connues(train, debut)
    assert 0 < len(connues) < len(train) and connues.date_estimee.max() < debut


def test_une_photo_de_suivi_ne_montre_que_ce_qu_on_savait_ce_jour_la():
    df = ajouter_cible(pd.DataFrame([
        ligne("2018-01-01", "2018-01-20", "2018-01-25", oid="tard") | {"date_expedition": j("2018-01-15")},
        ligne("2018-01-01", "2018-01-20", "2018-01-05", oid="vite") | {"date_expedition": j("2018-01-02")}]))
    photos = photos_de_suivi(df, (10, 2)).set_index("jours_restants")
    assert set(photos.order_id) == {"tard"}                        # la commande déjà livrée n'est plus à suivre
    assert photos.expediee[10] == 0 and photos.jours_depuis_expedition[10] == -1
    assert photos.expediee[2] == 1 and photos.jours_depuis_expedition[2] == 3


def test_un_delai_court_est_photographie_le_lendemain_de_l_achat():
    df = ajouter_cible(pd.DataFrame([ligne("2018-01-01 10:00", "2018-01-05", "2018-01-09")
                                     | {"date_expedition": j("2018-01-03")}]))
    assert list(photos_de_suivi(df, (7,)).jours_ecoules) == [1]


def test_les_commandes_en_cours_ne_donnent_pas_la_reponse():
    df = pd.read_csv(get_settings().en_cours_path)
    assert len(df) and "date_livraison" not in df and TARGET not in df
    assert not (df.date_expedition.dropna() >= df.date_du_jour.iloc[0]).any()


def test_distance_sao_paulo_rio():
    assert distance_km(-23.55, -46.63, -22.91, -43.17) == pytest.approx(360, abs=10)


def test_les_vraies_donnees_ne_sont_jamais_remplacees_par_des_fausses():
    assert main(["--synthetique"]) == 1
