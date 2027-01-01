"""Tableau de bord de DeliveryWatch. Il ne charge jamais le modèle : tout passe par l'API.

Lancement (l'API doit tourner) : python -m streamlit run ui/app.py
"""
import os

import httpx
import pandas as pd
import streamlit as st

from deliverywatch.client import Client, ErreurAPI, vers_json
from deliverywatch.config import ALERTE, LISTE_JOURS_MIN, LISTE_TAILLE, get_settings
from deliverywatch.explain import LIBELLES

st.set_page_config(page_title="DeliveryWatch", page_icon="📦", layout="wide")
ACTIONS = {"contacter_client": "Contacter le client", "relancer_transporteur": "Relancer le transporteur ou le vendeur",
           "ne_rien_faire": "Ne rien faire"}
NIVEAUX = {"alerte": "🔴 Alerte", "a_surveiller": "🟠 À surveiller", "aucun": "⚪ Aucun"}


@st.cache_data
def lire(chemin: str, modifie: float) -> pd.DataFrame:
    """Lu une seule fois : Streamlit relance tout le script à chaque clic. `modifie` renouvelle le cache."""
    return pd.read_csv(chemin)


def lire_fichier(chemin) -> pd.DataFrame | None:
    return lire(str(chemin), chemin.stat().st_mtime) if chemin.exists() else None


def appeler(fonction, *args):
    """Un appel à l'API ; en cas de problème, un message clair et None."""
    try:
        return fonction(*args)
    except ErreurAPI as e:
        st.warning("Clé API absente ou refusée : vérifiez-la dans la barre de gauche." if e.code == 401
                   else f"L'API refuse la demande ({e.code}) : {e.detail}")
    except httpx.HTTPError:
        st.error("API injoignable : est-elle lancée ?")
    return None


st.title("📦 DeliveryWatch")
with st.sidebar:
    url = st.text_input("Adresse de l'API", os.getenv("DW_API_URL", "http://localhost:8000"))
    cle = st.text_input("Clé API", type="password")
    st.caption("L'application aide à décider. Elle n'envoie rien et n'agit jamais à votre place.")
client = Client(url, cle)
s = get_settings()
onglet_commandes, onglet_donnees, onglet_assistant = st.tabs(["Commandes", "Données", "Assistant"])


def afficher_detail(ligne: pd.Series) -> None:
    st.subheader(f"Commande {ligne.order_id[:8]}")
    a, b, c = st.columns(3)
    a.metric("Risque de retard", f"{ligne.risque:.0%}")
    b.metric("Date promise", str(ligne.date_estimee)[:10])
    c.metric("Colis expédié", "non" if pd.isna(ligne.date_expedition) else str(ligne.date_expedition)[:10])
    if ligne.moment == "date_depassee":
        st.error("La date promise est déjà dépassée. C'est un constat, pas une prédiction.")
    elif (exp := appeler(client.expliquer, vers_json(ligne.to_dict()))) is not None:
        st.write("**Pourquoi ce score ?** Les cinq raisons les plus fortes :")
        for nom, v in list(exp["contributions"].items())[:5]:
            valeur = exp["valeurs"][nom]
            if nom == "expediee":
                valeur = "oui" if valeur else "non"
            elif nom == "vendeur_taux_retard":
                valeur = f"{valeur:.1%}"
            elif nom == "jours_depuis_expedition" and valeur == -1:
                valeur = "pas encore parti"
            elif isinstance(valeur, float):
                valeur = f"{valeur:g}"
            st.write(f"- {'🔺 augmente' if v > 0 else '🔽 diminue'} le risque : {LIBELLES[nom]} = {valeur}")
        st.caption("Ces raisons expliquent le calcul du modèle, pas la cause réelle du retard. "
                   "Le transporteur n'est pas connu des données.")
    with st.form(f"retour-{ligne.order_id}"):
        action = st.radio("Votre décision", list(ACTIONS), format_func=ACTIONS.get, horizontal=True)
        utile = st.checkbox("Cette alerte était utile", value=True)
        if st.form_submit_button("Enregistrer") and appeler(client.retour, ligne.order_id, action, utile):
            st.success("Décision enregistrée. Aucun message n'a été envoyé.")


with onglet_commandes:
    commandes = lire_fichier(s.en_cours_path)
    if commandes is None:
        st.info("Pas de commandes en cours : lancez python -m deliverywatch.data")
    elif not cle:
        st.info("Entrez votre clé API dans la barre de gauche pour voir les commandes à risque.")
    else:
        # Une fois calculés, les scores restent en mémoire pour la session
        jeton = (url, cle, len(commandes))
        if st.session_state.get("jeton") != jeton:
            with st.spinner("Calcul du risque des commandes en cours..."):
                scores = appeler(client.predire_lot, [vers_json(x) for x in commandes.to_dict("records")])
            if scores is not None:
                st.session_state.update(jeton=jeton, scores=scores)
        if st.session_state.get("jeton") == jeton:
            p = pd.DataFrame(st.session_state.scores)
            df = commandes.assign(risque=p.probabilite_retard, niveau=p.niveau, moment=p.moment)
            jour = str(df.date_du_jour.iloc[0])[:10]
            st.caption(f"Situation au {jour} (données Olist). Triées de la plus risquée à la moins risquée.")
            a, b, c, d = st.columns(4)
            a.metric("Commandes en cours", len(df))
            b.metric("Alertes", int(((df.niveau == "alerte") & (df.moment == "suivi")).sum()),
                     help=f"Risque élevé, à {ALERTE['jours']} jours ou moins de la date promise")
            c.metric("À surveiller", int((df.niveau == "a_surveiller").sum()),
                     help="Risque élevé, mais la date promise est encore loin")
            d.metric("Date promise dépassée", int((df.moment == "date_depassee").sum()))

            f1, f2, f3, f4 = st.columns(4)
            vue = f1.selectbox("Afficher", ["Liste du jour", "Alertes", "À surveiller", "Date dépassée", "Toutes"])
            etats = f2.multiselect("État du client", sorted(df.etat_client.unique()))
            vendeurs = f3.multiselect("Vendeur", sorted(df.seller_id.unique()), format_func=lambda v: v[:8])
            horizon = f4.slider("Date promise dans moins de (jours)", 1, 60, 60)
            restants = (pd.to_datetime(df.date_estimee) - pd.Timestamp(jour)).dt.days
            garde = restants <= horizon
            if vue == "Liste du jour":           # choisie avant les filtres : ils ne font que la réduire
                a_temps = df[(df.moment == "suivi") & (restants >= LISTE_JOURS_MIN)]
                garde &= df.index.isin(a_temps.nlargest(LISTE_TAILLE, "risque").index)
                st.caption(f"Les {LISTE_TAILLE} commandes les plus risquées, à au moins {LISTE_JOURS_MIN} jours de la date "
                           "promise. Les autres commandes restent visibles avec « Afficher ».")
            elif vue == "Alertes":
                garde &= (df.niveau == "alerte") & (df.moment == "suivi")
            elif vue == "À surveiller":
                garde &= df.niveau == "a_surveiller"
            elif vue == "Date dépassée":
                garde &= df.moment == "date_depassee"
            if etats:
                garde &= df.etat_client.isin(etats)
            if vendeurs:
                garde &= df.seller_id.isin(vendeurs)
            liste = df[garde].sort_values("risque", ascending=False).reset_index(drop=True)
            if liste.empty:
                st.info("Aucune commande avec ces filtres.")
            else:
                tableau = pd.DataFrame({
                    "Commande": liste.order_id.str[:8], "Risque": liste.risque * 100,
                    "Niveau": liste.niveau.map(NIVEAUX),
                    "Date promise": liste.date_estimee.str[:10],
                    "Expédiée": liste.date_expedition.notna(), "Vendeur": liste.seller_id.str[:8],
                    "Trajet": liste.etat_vendeur + " → " + liste.etat_client, "Prix (BRL)": liste.prix_total})
                choix = st.dataframe(
                    tableau, hide_index=True, on_select="rerun", selection_mode="single-row", key="liste",
                    column_config={"Risque": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100)})
                lignes = choix.selection.rows
                afficher_detail(liste.iloc[lignes[0] if lignes and lignes[0] < len(liste) else 0])

with onglet_donnees:
    passe = lire_fichier(s.commandes_path)
    if passe is None:
        st.info("Les données d'entraînement ne sont pas sur cette machine.")
    else:
        a, b, c = st.columns(3)
        a.metric("Commandes livrées", f"{len(passe):,}".replace(",", " "))
        b.metric("En retard", f"{passe.retard.mean():.1%}")
        c.metric("Délai promis médian", f"{passe.delai_estime_jours.median():.0f} jours")
        st.subheader("Part de commandes en retard, par mois d'achat")
        mois = passe.groupby(passe.date_achat.str[:7]).retard.agg(["mean", "size"])
        st.line_chart(mois[mois["size"] >= 100]["mean"].mul(100).rename("retard (%)"))
        st.subheader("Part de commandes en retard, selon une variable")
        variable = st.selectbox("Variable", ["distance_km", "delai_estime_jours", "etat_client", "etat_vendeur",
                                             "vendeur_taux_retard", "poids_g", "frais_port"], format_func=LIBELLES.get)
        if variable.startswith("etat"):
            groupes = passe[variable]
        else:
            tranches = pd.qcut(passe[variable], 8, duplicates="drop")          # une valeur absente reste hors des tranches
            groupes = tranches.cat.rename_categories([round(i.mid, 2) for i in tranches.cat.categories])
        g = passe.groupby(groupes, observed=True).retard.agg(["mean", "size"])
        st.bar_chart(g[g["size"] >= 100]["mean"].mul(100).rename("retard (%)"))

with onglet_assistant:
    st.subheader("Chercher une procédure")
    with st.form("question"):
        texte = st.text_input("Votre question", max_chars=500, placeholder="Que faire si le colis est perdu ?")
        if st.form_submit_button("Demander") and len(texte) >= 3:
            with st.spinner("Lecture des procédures (5 à 45 s sans carte graphique)..."):
                r = appeler(client.question, texte)
            if r is not None:
                st.info(r["reponse"])
                st.caption("Sources : " + (", ".join(r["sources"]) or "aucune") + ". Vérifiez le document avant d'agir.")
    st.subheader("Transformer un message en incident")
    with st.form("message"):
        message = st.text_area("Message reçu", max_chars=1000)
        if st.form_submit_button("Lire le message") and len(message) >= 3:
            with st.spinner("Lecture du message..."):
                incident = appeler(client.incident, message)
            if incident is not None:
                st.session_state["incident"] = incident
    if (incident := st.session_state.get("incident")) is not None:
        st.write("**À vérifier :** le modèle peut se tromper.")
        types = ["retard", "colis_perdu", "colis_abime", "adresse_incorrecte", "autre"]
        with st.form("confirmer"):
            type_ = st.selectbox("Type", types, index=types.index(incident["type"]))
            numero = st.text_input("Commande", incident["numero_commande"] or "")
            urgence = st.slider("Urgence", 1, 3, incident["urgence"])
            if st.form_submit_button("Confirmer"):
                st.session_state.setdefault("incidents", []).append(
                    {"type": type_, "commande": numero, "urgence": urgence})
                del st.session_state["incident"]
                st.rerun()
    if st.session_state.get("incidents"):
        st.write("Incidents confirmés pendant cette session :")
        st.dataframe(pd.DataFrame(st.session_state["incidents"]), hide_index=True)
