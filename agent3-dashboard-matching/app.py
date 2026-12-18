"""Dashboard de matching offres <-> freelances.

Lancer :  streamlit run app.py
"""
import io
from pathlib import Path

import pandas as pd
import streamlit as st

from matching import config, domaines, moteur

ICI = Path(__file__).parent
st.set_page_config(page_title="Matching offres-freelances", layout="wide")


def _fichier(libelle, defaut, cle):
    up = st.sidebar.file_uploader(libelle, type="csv", key=cle)
    if up is not None:
        chemin = ICI / "data" / f"_{cle}.csv"
        chemin.write_bytes(up.getvalue())
        return chemin
    chemin = st.sidebar.text_input(f"ou chemin du fichier ({libelle.lower()})", str(defaut), key=cle + "_p")
    return Path(chemin)


# ------------------------------------------------------------------ réglages
st.sidebar.header("Données")
f_offres = _fichier("Offres (agent 1)", ICI / "data" / "offres_exemple.csv", "offres")
f_freel = _fichier("Freelances (agent 2)", ICI / "data" / "freelances.csv", "freelances")

st.sidebar.header("Réglages")
marge_cible = st.sidebar.slider("Marge cible", 0.10, 0.80, config.MARGE_CIBLE, 0.05, format="%.2f")
poids_marge = st.sidebar.slider("Poids de la marge dans le score", 0.0, 1.0, config.POIDS_MARGE, 0.1)
top_n = st.sidebar.number_input("Freelances proposés par offre", 1, 10, config.TOP_N)
eur = st.sidebar.number_input("1 EUR = ? USD (à mettre à jour)", 0.0, 3.0, 0.0, 0.01,
                              help="Laissez 0 pour ignorer les offres en euros.")
taux_usd = dict(config.TAUX_USD)
if eur > 0:
    taux_usd["EUR"] = eur
with st.sidebar.expander("Frais de vente Freelancer / achat Fiverr"):
    fv = st.number_input("Commission Freelancer", 0.0, 0.5, config.FRAIS_VENTE["freelancer"]["taux"], 0.01)
    fv_min = st.number_input("Minimum Freelancer ($)", 0.0, 50.0, config.FRAIS_VENTE["freelancer"]["minimum"])
    fa = st.number_input("Frais Fiverr", 0.0, 0.5, config.FRAIS_ACHAT["fiverr"]["taux"], 0.005, format="%.3f")
    fa_sup = st.number_input("Supplément Fiverr ($)", 0.0, 50.0, config.FRAIS_ACHAT["fiverr"]["supplement"])
    fa_seuil = st.number_input("Seuil du supplément ($)", 0.0, 2000.0, config.FRAIS_ACHAT["fiverr"]["seuil"])
frais_vente = {**config.FRAIS_VENTE, "freelancer": {"taux": fv, "minimum": fv_min}}
frais_achat = {"fiverr": {"taux": fa, "supplement": fa_sup, "seuil": fa_seuil}}

for f, quoi in ((f_offres, "offres"), (f_freel, "freelances")):
    if not f.exists():
        st.warning(f"Fichier des {quoi} introuvable : {f}. Chargez-le dans la barre de gauche.")
        st.stop()

res = moteur.lancer(f_offres, f_freel, taux_usd=taux_usd, marge_cible=marge_cible,
                    poids_marge=poids_marge, top_n=int(top_n),
                    frais_vente=frais_vente, frais_achat=frais_achat)

# ------------------------------------------------------------------ tableaux
lignes = [{
    "Offre": m.offre.id, "Titre": m.offre.titre, "Métier": m.offre.domaine, "Rang": m.rang,
    "Freelance": m.freelance.nom, "Pseudo": m.freelance.pseudo, "Note": m.freelance.note,
    "Avis": m.freelance.nb_avis, "Niveau": m.freelance.niveau, "Pays": m.freelance.pays,
    "Prix client $": m.marge.prix_client, "Tarif Fiverr $": m.freelance.prix,
    "Frais de vente $": m.marge.frais_vente, "Achat $": m.marge.achat,
    "Marge $": m.marge.marge, "Taux": m.marge.taux, "Qualité": m.freelance.qualite,
    "Score": m.score, "Lien freelance": m.freelance.url, "Lien offre": m.offre.url,
} for m in res.matches]
df = pd.DataFrame(lignes)
avec_match = {m.offre.id for m in res.matches}

st.title("Matching offres ↔ freelances")
k = st.columns(4)
k[0].metric("Offres", len(res.offres))
k[1].metric("Offres avec un match", len(avec_match))
k[2].metric("Freelances", len(res.freelances))
k[3].metric("Marge des n°1 ($)", f"{df[df['Rang'] == 1]['Marge $'].sum():,.0f}" if len(df) else "0")
st.caption("Le tarif Fiverr est le forfait de base du gig : la marge réelle sera souvent plus basse.")

metiers = sorted({o.domaine for o in res.offres})
choix = st.multiselect("Métiers", metiers, default=metiers)
onglet_offres, onglet_matches, onglet_sans = st.tabs(["Par offre", "Tous les matches", "Offres sans match"])

with onglet_offres:
    offres = [o for o in res.offres if o.domaine in choix and o.id in avec_match]
    if not offres:
        st.info("Aucune offre avec un match dans cette sélection.")
    for o in offres:
        sous = df[df["Offre"] == o.id]
        n1 = sous.iloc[0]
        with st.expander(f"{o.id} · {o.titre} — {o.domaine} — {o.prix_client:.0f} $ · "
                         f"marge du n°1 {n1['Marge $']:.0f} $ ({n1['Taux']:.0%})"):
            if o.description:
                st.write(o.description)
            if o.url:
                st.markdown(f"[Voir l'offre]({o.url})")
            st.dataframe(
                sous[["Rang", "Freelance", "Note", "Avis", "Niveau", "Pays", "Tarif Fiverr $",
                      "Achat $", "Frais de vente $", "Marge $", "Taux", "Qualité", "Score", "Lien freelance"]],
                hide_index=True, use_container_width=True,
                column_config={"Taux": st.column_config.NumberColumn(format="percent"),
                               "Lien freelance": st.column_config.LinkColumn(display_text="profil")})

with onglet_matches:
    vue = df[df["Métier"].isin(choix)] if len(df) else df
    st.dataframe(vue, hide_index=True, use_container_width=True,
                 column_config={"Taux": st.column_config.NumberColumn(format="percent"),
                                "Lien freelance": st.column_config.LinkColumn(display_text="profil"),
                                "Lien offre": st.column_config.LinkColumn(display_text="offre")})
    # Export au format de l'onglet Missions du classeur de pilotage (une ligne par offre, freelance n°1)
    n1 = vue[vue["Rang"] == 1] if len(vue) else vue
    missions = pd.DataFrame({
        "ID": n1.get("Offre"), "Mission": n1.get("Titre"), "Étape": "Piste", "Prestataire": n1.get("Pseudo"),
        "Prix client": n1.get("Prix client $"), "Tarif Fiverr": n1.get("Tarif Fiverr $"), "Autres coûts": 0,
        "Score /100": n1.get("Score"), "Annonce": n1.get("Lien offre"), "Offre Fiverr": n1.get("Lien freelance"),
    })
    buf = io.StringIO()
    missions.to_csv(buf, sep=";", index=False, decimal=",")
    st.download_button("Exporter les n°1 vers Missions (CSV)", "\ufeff" + buf.getvalue(),
                       "missions.csv", "text/csv")

with onglet_sans:
    sans = [o for o in res.offres if o.id not in avec_match and o.domaine in choix]
    raison = lambda o: (o.probleme or ("métier non reconnu" if o.domaine == domaines.NON_CLASSE
                                       else "aucun freelance avec une marge positive"))
    st.dataframe(pd.DataFrame([{"Offre": o.id, "Titre": o.titre, "Métier": o.domaine,
                                "Prix client $": o.prix_client, "Raison": raison(o)} for o in sans]),
                 hide_index=True, use_container_width=True)
