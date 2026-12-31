"""Des fichiers Olist à un tableau prêt pour le modèle : une ligne par commande livrée.

Usage : python -m deliverywatch.data                  (lit data/raw, écrit data/commandes.csv)
        python -m deliverywatch.data --synthetique    (petites données inventées, pour la CI)

Règle la plus importante : une variable n'utilise que ce qui était connu au moment du score.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from deliverywatch.config import SEED, TARGET, VARIABLES_COMMANDE, VARIABLES_ECARTEES, Settings, get_settings

JOUR = pd.Timedelta(days=1)
LISSAGE = 20              # un vendeur avec peu de commandes reste proche du taux moyen
DATE_DEMO = "2018-08-01"  # « aujourd'hui » dans le tableau de bord : une date du jeu de test
DATES = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
         "order_delivered_customer_date", "order_estimated_delivery_date"]


def lire_olist(dossier: Path) -> dict[str, pd.DataFrame]:
    """Les six fichiers utiles. Les avis et les paiements ne sont pas lus."""
    noms = ["orders", "order_items", "products", "sellers", "customers", "geolocation"]
    tables = {}
    for nom in noms:
        chemin = dossier / f"olist_{nom}_dataset.csv"
        if not chemin.exists():
            raise FileNotFoundError(f"{chemin} absent : placez les fichiers Olist dans {dossier} (voir README)")
        tables[nom] = pd.read_csv(chemin, parse_dates=DATES if nom == "orders" else None)
    tables["order_items"]["shipping_limit_date"] = pd.to_datetime(tables["order_items"]["shipping_limit_date"])
    return tables


def distance_km(lat1, lng1, lat2, lng2):
    """Distance à vol d'oiseau (formule de haversine)."""
    lat1, lng1, lat2, lng2 = (np.radians(v) for v in (lat1, lng1, lat2, lng2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def assembler(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Une ligne par commande : les articles sont additionnés, le vendeur est celui de l'article le plus cher."""
    items = t["order_items"].merge(t["products"], on="product_id", how="left").merge(
        t["sellers"], on="seller_id", how="left")
    items["volume_cm3"] = items.product_length_cm * items.product_height_cm * items.product_width_cm
    par_commande = items.groupby("order_id").agg(
        prix_total=("price", "sum"), frais_port=("freight_value", "sum"),
        nb_articles=("order_item_id", "size"), nb_vendeurs=("seller_id", "nunique"),
        poids_g=("product_weight_g", lambda s: s.sum(min_count=1)),
        volume_cm3=("volume_cm3", lambda s: s.sum(min_count=1)),
        limite_expedition=("shipping_limit_date", "max"),
    )
    principal = items.sort_values(["price", "order_item_id"], ascending=[False, True]).drop_duplicates("order_id")
    principal = principal.set_index("order_id")[
        ["seller_id", "seller_state", "seller_zip_code_prefix", "product_category_name"]]

    df = t["orders"].merge(t["customers"], on="customer_id").set_index("order_id")
    df = df.join(par_commande, how="inner").join(principal)     # sans article, une commande est inutilisable

    geo = t["geolocation"]
    geo = geo[geo.geolocation_lat.between(-34, 6) & geo.geolocation_lng.between(-74, -34)]  # hors Brésil : erreur
    centre = geo.groupby("geolocation_zip_code_prefix")[["geolocation_lat", "geolocation_lng"]].median()
    client = centre.reindex(df.customer_zip_code_prefix).to_numpy()
    vendeur = centre.reindex(df.seller_zip_code_prefix).to_numpy()
    df["distance_km"] = distance_km(client[:, 0], client[:, 1], vendeur[:, 0], vendeur[:, 1]).round(1)
    return df.rename(columns={
        "order_purchase_timestamp": "date_achat", "order_estimated_delivery_date": "date_estimee",
        "order_delivered_customer_date": "date_livraison", "order_delivered_carrier_date": "date_expedition",
        "customer_state": "etat_client", "seller_state": "etat_vendeur", "product_category_name": "categorie",
    }).reset_index()


def ajouter_cible(df: pd.DataFrame) -> pd.DataFrame:
    """En retard = livrée un jour APRÈS la date estimée. Livrée le jour promis, elle est à l'heure."""
    df = df.copy()
    df[TARGET] = (df.date_livraison.dt.normalize() > df.date_estimee.dt.normalize()).astype(int)
    return df


def historique(cles, dates, passe_cles, passe_dates, passe_retards) -> tuple[np.ndarray, np.ndarray]:
    """Pour chaque commande : combien d'issues sont déjà connues pour sa clé (vendeur, trajet), dont combien en retard."""
    passe = pd.DataFrame({"cle": passe_cles, "date": passe_dates, "retard": passe_retards}).sort_values("date")
    groupes = {c: (g.date.to_numpy(), np.concatenate([[0], g.retard.to_numpy().cumsum()]))
               for c, g in passe.groupby("cle", sort=False)}
    n, k = np.zeros(len(cles)), np.zeros(len(cles))
    courant = pd.DataFrame({"cle": np.asarray(cles), "date": np.asarray(dates)})
    for cle, g in courant.groupby("cle", sort=False):
        if cle in groupes:
            connues, cumul = groupes[cle]
            pos = np.searchsorted(connues, g.date.to_numpy(), side="left")   # strictement avant l'achat
            n[g.index], k[g.index] = pos, cumul[pos]
    return n, k


def ajouter_variables(df: pd.DataFrame, livrees: pd.DataFrame) -> pd.DataFrame:
    """Les variables connues à la validation. `livrees` fournit l'historique des vendeurs et des trajets."""
    df = df.reset_index(drop=True).copy()
    achat = df.date_achat
    df["delai_estime_jours"] = (df.date_estimee.dt.normalize() - achat.dt.normalize()).dt.days
    df["delai_expedition_jours"] = (df.limite_expedition.dt.normalize() - achat.dt.normalize()).dt.days
    df["mois"], df["jour_semaine"] = achat.dt.month, achat.dt.dayofweek

    # Une issue est connue à la livraison, ou dès le lendemain de la date promise si le colis n'est pas arrivé
    connue = livrees[["date_livraison"]].assign(limite=livrees.date_estimee.dt.normalize() + JOUR).min(axis=1)
    y = livrees[TARGET]
    un = np.zeros(len(df)), np.zeros(len(livrees))
    n, k = historique(un[0], achat, un[1], connue, y)
    moyen = (k + 1) / (n + 15)                                       # taux moyen connu à cette date
    n30, k30 = historique(un[0], achat - 30 * JOUR, un[1], connue, y)
    df["taux_retard_recent"] = (k - k30 + LISSAGE * moyen) / (n - n30 + LISSAGE)     # sur 30 jours

    n, k = historique(df.seller_id, achat, livrees.seller_id, connue, y)
    df["vendeur_nb_commandes"] = n.astype(int)
    df["vendeur_taux_retard"] = (k + LISSAGE * moyen) / (n + LISSAGE)
    n, k = historique(df.etat_vendeur + ">" + df.etat_client, achat,
                      livrees.etat_vendeur + ">" + livrees.etat_client, connue, y)
    df["trajet_taux_retard"] = (k + LISSAGE * moyen) / (n + LISSAGE)
    taux = ["taux_retard_recent", "vendeur_taux_retard", "trajet_taux_retard"]
    df[taux] = df[taux].round(4)
    df["categorie"] = df.categorie.fillna("inconnue")
    return df


def preparer(settings: Settings) -> dict:
    """Lit Olist, écrit commandes.csv et commandes_en_cours.csv, et rend les nombres à noter dans le rapport."""
    df = assembler(lire_olist(settings.raw_dir))
    livrees = ajouter_cible(df[(df.order_status == "delivered") & df.date_livraison.notna()])
    garde = ["order_id", "seller_id", "date_achat", "date_estimee", "date_expedition", "date_livraison"]
    propres = ajouter_variables(livrees, livrees).sort_values("date_achat")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    propres[garde + VARIABLES_COMMANDE + VARIABLES_ECARTEES + [TARGET]].to_csv(settings.commandes_path, index=False)

    # Les commandes en cours le jour de la démonstration. Leur issue n'est PAS écrite dans le fichier.
    jour = min(pd.Timestamp(DATE_DEMO), livrees.date_achat.max() - 20 * JOUR).normalize()
    en_cours = df[(df.date_achat < jour) & ~(df.date_livraison < jour)
                  & ~df.order_status.isin(["canceled", "unavailable"])
                  & (df.date_estimee >= jour - 7 * JOUR)]
    en_cours = ajouter_variables(en_cours, livrees)
    en_cours.loc[en_cours.date_expedition >= jour, "date_expedition"] = pd.NaT     # pas encore connu ce jour-là
    en_cours["date_du_jour"] = jour
    colonnes = garde[:-1] + ["limite_expedition", "date_du_jour"] + VARIABLES_COMMANDE     # sans date_livraison
    en_cours[colonnes].to_csv(settings.en_cours_path, index=False)
    return {
        "commandes": len(df), "livrees": len(propres), "exclues": len(df) - len(propres),
        "retards": int(propres[TARGET].sum()), "taux_retard": round(float(propres[TARGET].mean()), 4),
        "en_cours": len(en_cours), "date_du_jour": str(jour.date()),
    }


def charger(settings: Settings) -> pd.DataFrame:
    """Relit commandes.csv et vérifie qu'il contient tout ce que le modèle attend."""
    dates = ["date_achat", "date_estimee", "date_expedition", "date_livraison"]
    df = pd.read_csv(settings.commandes_path, parse_dates=dates)
    manquantes = [c for c in VARIABLES_COMMANDE + [TARGET] if c not in df]
    if manquantes:
        raise ValueError(f"Colonnes manquantes dans {settings.commandes_path} : {manquantes}")
    return df


def decouper(df: pd.DataFrame, validation: float = 0.15, test: float = 0.15):
    """Découpage par date d'achat : le passé pour apprendre, puis la validation, puis le test. Aucun hasard."""
    df = df.sort_values("date_achat", kind="stable")
    debut_val = df.date_achat.iloc[int(len(df) * (1 - validation - test))].normalize()
    debut_test = df.date_achat.iloc[int(len(df) * (1 - test))].normalize()
    return (df[df.date_achat < debut_val],
            df[(df.date_achat >= debut_val) & (df.date_achat < debut_test)],
            df[df.date_achat >= debut_test])


def issues_connues(df: pd.DataFrame, jour: pd.Timestamp) -> pd.DataFrame:
    """Les commandes dont la date promise est passée avant `jour` : ce jour-là, on sait si elles étaient en retard."""
    return df[df.date_estimee < jour]


def photos_de_suivi(df: pd.DataFrame, jours_avant: tuple[int, ...]) -> pd.DataFrame:
    """L'état de chaque commande N jours avant la date promise, si elle n'est pas encore livrée ce jour-là.

    Délai promis plus court que N jours : la photo est prise le lendemain de l'achat."""
    lendemain = df.date_achat.dt.normalize() + JOUR
    photos = []
    for n in jours_avant:
        jour = (df.date_estimee.dt.normalize() - n * JOUR).clip(lower=lendemain)
        p = df[df.date_livraison >= jour]
        photos.append(ajouter_etat(p, jour.loc[p.index]))
    return pd.concat(photos, ignore_index=True).drop_duplicates(["order_id", "jours_ecoules"], ignore_index=True)


def ajouter_etat(df: pd.DataFrame, jour) -> pd.DataFrame:
    """Les quatre variables de suivi, vues le matin de `jour`."""
    df = df.copy()
    df["jours_ecoules"] = (jour - df.date_achat.dt.normalize()).dt.days
    df["jours_restants"] = (df.date_estimee.dt.normalize() - jour).dt.days
    partie = df.date_expedition < jour
    df["expediee"] = partie.astype(int)
    # -1 tant que le colis n'est pas parti
    df["jours_depuis_expedition"] = (jour - df.date_expedition.dt.normalize()).dt.days.where(partie, -1).astype(int)
    return df


def ecrire_synthetique(dossier: Path, n: int = 4000, seed: int = SEED) -> None:
    """De petits fichiers au format Olist, inventés : la CI ne peut pas télécharger les vraies données."""
    rng = np.random.default_rng(seed)
    dossier.mkdir(parents=True, exist_ok=True)
    etats = {"SP": (-23.5, -46.6), "RJ": (-22.9, -43.2), "MG": (-19.9, -43.9), "BA": (-12.9, -38.5), "AM": (-3.1, -60.0)}
    noms = list(etats)
    prefixes = {e: 1000 * (i + 1) for i, e in enumerate(noms)}
    pd.DataFrame([{"geolocation_zip_code_prefix": prefixes[e], "geolocation_lat": lat, "geolocation_lng": lng,
                   "geolocation_city": e, "geolocation_state": e} for e, (lat, lng) in etats.items()]
                 ).to_csv(dossier / "olist_geolocation_dataset.csv", index=False)

    vendeurs = [f"v{i}" for i in range(40)]
    etat_v = rng.choice(noms[:3], 40)
    lenteur = rng.gamma(2, 1.0, 40)
    pd.DataFrame({"seller_id": vendeurs, "seller_zip_code_prefix": [prefixes[e] for e in etat_v],
                  "seller_city": etat_v, "seller_state": etat_v}
                 ).to_csv(dossier / "olist_sellers_dataset.csv", index=False)
    pd.DataFrame({"product_id": [f"p{i}" for i in range(60)],
                  "product_category_name": rng.choice(["perfumaria", "moveis_decoracao", "informatica"], 60),
                  "product_weight_g": rng.integers(100, 15000, 60), "product_length_cm": rng.integers(10, 60, 60),
                  "product_height_cm": rng.integers(5, 40, 60), "product_width_cm": rng.integers(10, 50, 60)}
                 ).to_csv(dossier / "olist_products_dataset.csv", index=False)

    ids = [f"c{i}" for i in range(n)]
    etat_c = rng.choice(noms, n, p=[0.45, 0.2, 0.2, 0.1, 0.05])
    pd.DataFrame({"customer_id": ids, "customer_unique_id": ids,
                  "customer_zip_code_prefix": [prefixes[e] for e in etat_c],
                  "customer_city": etat_c, "customer_state": etat_c}
                 ).to_csv(dossier / "olist_customers_dataset.csv", index=False)

    v = rng.integers(0, 40, n)
    achat = pd.Series(pd.Timestamp("2017-10-01") + pd.to_timedelta(np.sort(rng.uniform(0, 330, n)), unit="D")).dt.round("s")
    loin = np.array([abs(noms.index(a) - noms.index(b)) for a, b in zip(etat_c, etat_v[v], strict=True)])
    expedition = achat + pd.to_timedelta(rng.gamma(2, 0.8, n) + lenteur[v], unit="D")
    livraison = expedition + pd.to_timedelta(rng.gamma(3, 1.6, n) + 2 * loin, unit="D")
    estimee = (achat + pd.to_timedelta(10 + 2 * loin + rng.integers(0, 6, n), unit="D")).dt.normalize()
    commandes = pd.DataFrame({
        "order_id": [f"o{i}" for i in range(n)], "customer_id": ids, "order_status": "delivered",
        "order_purchase_timestamp": achat, "order_approved_at": achat,
        "order_delivered_carrier_date": expedition.dt.round("s"),
        "order_delivered_customer_date": livraison.dt.round("s"), "order_estimated_delivery_date": estimee})
    annulees = rng.random(n) < 0.02
    commandes.loc[annulees, "order_status"] = "canceled"
    commandes.loc[annulees, ["order_delivered_carrier_date", "order_delivered_customer_date"]] = pd.NaT
    commandes.to_csv(dossier / "olist_orders_dataset.csv", index=False)
    pd.DataFrame({"order_id": commandes.order_id, "order_item_id": 1, "product_id": [f"p{i}" for i in rng.integers(0, 60, n)],
                  "seller_id": [vendeurs[i] for i in v], "shipping_limit_date": achat + pd.Timedelta(days=5),
                  "price": rng.gamma(2, 60, n).round(2), "freight_value": (10 + 5 * loin + rng.random(n) * 10).round(2)}
                 ).to_csv(dossier / "olist_order_items_dataset.csv", index=False)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m deliverywatch.data")
    p.add_argument("--synthetique", action="store_true", help="invente de petites données si data/raw est vide")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    s = get_settings()
    if args.synthetique:
        if (s.raw_dir / "olist_orders_dataset.csv").exists():
            print(f"{s.raw_dir} contient déjà des données : rien n'est inventé par-dessus.")
            return 1
        ecrire_synthetique(s.raw_dir)
    for nom, valeur in preparer(s).items():
        print(f"{nom:<14} {valeur}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
