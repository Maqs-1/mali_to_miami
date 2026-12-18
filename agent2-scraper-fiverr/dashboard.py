"""Dashboard de classement des freelances.  Lancer :  streamlit run dashboard.py"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from agent import db
from agent.scoring import score_all

LEVEL_LABELS = {"new": "Nouveau", "level_one": "Niveau 1", "level_two": "Niveau 2",
                "top_rated": "Top Rated", "pro": "Pro"}

st.set_page_config(page_title="Classement freelances", layout="wide")
st.title("Classement des freelances")

db_path = st.sidebar.text_input("Base de données", "data/freelances.db")
conn = db.connect(db_path)
freelancers = db.load_freelancers(conn)
analyses = db.load_analyses(conn)

if not freelancers:
    st.info('Aucun profil pour l\'instant. Lancez `python cli.py bulk` (collecte rapide) ou `python cli.py scrape "votre recherche"`.')
    st.stop()

# ---- Filtres (une ligne au-dessus des résultats)
queries = sorted({f.query for f in freelancers})
sources = sorted({f.source for f in freelancers})
c1, c2, c3, c4 = st.columns(4)
labels = {q: next((f.main_skill for f in freelancers if f.query == q and f.main_skill), None) for q in queries}
query = c1.selectbox("Recherche", queries, format_func=lambda q: f"{labels[q]} ({q})" if labels[q] else q)
source = c2.multiselect("Plateforme", sources, default=sources)
min_reviews = c3.number_input("Avis minimum", 0, 10_000, 0, step=5)
w_price = c4.slider("Poids du prix (%)", 0, 100, 40, step=5,
                    help="Le reste va aux compétences. 40 % prix / 60 % compétences par défaut.")

group = [f for f in freelancers if f.query == query and f.source in source]
scores = {s.key: s for s in score_all(group, analyses, w_price / 100, 1 - w_price / 100)}

rows = []
for f in group:
    s, a = scores[f.key], analyses.get(f.key, {})
    if f.review_count < min_reviews:
        continue
    rows.append({
        "Score": s.total, "Prix /100": s.price, "Compétences /100": s.competence,
        "Freelance": f.name, "Pseudo": f.username, "Compétence": f.main_skill or f.query, "Plateforme": f.source,
        "Tarif dès": f.price_min, "Devise": f.currency, "Note": f.rating, "Avis": f.review_count,
        "Niveau": LEVEL_LABELS.get(f.level, f.level or "-"), "Pays": f.country,
        "Analyse avis": a.get("skill_score"), "Offre": f.gig_url, "_key": f.key,
    })
df = pd.DataFrame(rows).sort_values("Score", ascending=False).reset_index(drop=True)
df.index = df.index + 1

if df.empty:
    st.warning("Aucun profil ne correspond aux filtres.")
    st.stop()

# ---- Chiffres clés
k1, k2, k3, k4 = st.columns(4)
k1.metric("Profils classés", len(df))
k2.metric("Meilleur score", f"{df['Score'].iloc[0]:.0f}/100", df["Freelance"].iloc[0], delta_color="off")
k3.metric("Tarif médian", f"{df['Tarif dès'].median():.0f} {df['Devise'].iloc[0]}" if df["Tarif dès"].notna().any() else "-")
k4.metric("Analysés par Claude", sum(analyses.get(k, {}).get("method") == "claude" for k in df["_key"]))

# ---- Tableau de classement
score_col = lambda label: st.column_config.ProgressColumn(label, min_value=0, max_value=100, format="%.0f")
st.dataframe(
    df.drop(columns=["_key"]),
    width="stretch", height=520,
    column_config={
        "Score": score_col("Score /100"),
        "Prix /100": score_col("Prix /100"),
        "Compétences /100": score_col("Compétences /100"),
        "Tarif dès": st.column_config.NumberColumn(format="%.0f"),
        "Offre": st.column_config.LinkColumn("Offre", display_text="Ouvrir"),
    },
)

# ---- Prix vs compétences : où sont les bons rapports qualité/prix ?
st.subheader("Tarif et compétences")
st.caption("En haut à gauche : compétents et abordables. Survolez un point pour voir le freelance.")
plot = df.dropna(subset=["Tarif dès", "Compétences /100"])
if not plot.empty:
    st.scatter_chart(plot, x="Tarif dès", y="Compétences /100", size=None,
                     color="#2563eb", width="stretch")

# ---- Fiche détaillée
st.subheader("Fiche détaillée")
choice = st.selectbox("Freelance", df["Freelance"] + "  (" + df["Plateforme"] + ")")
key = df.loc[df["Freelance"] + "  (" + df["Plateforme"] + ")" == choice, "_key"].iloc[0]
f = next(x for x in group if x.key == key)
s, a = scores[key], analyses.get(key)

left, right = st.columns([1, 2])
with left:
    st.metric("Score global", f"{s.total:.0f}/100")
    st.write(f"**Prix** : {s.price if s.price is not None else '-'} /100 · "
             f"**Compétences** : {s.competence if s.competence is not None else '-'} /100")
    st.write("**Détail compétences**")
    labels = {"rating": "Note corrigée", "experience": "Expérience (nb d'avis)",
              "level": "Niveau plateforme", "reviews": "Analyse des avis"}
    for k, label in labels.items():
        if k in s.details:
            st.progress(s.details[k] / 100, text=f"{label} : {s.details[k]:.0f}")
    st.write(f"[Voir l'offre]({f.gig_url})")
with right:
    st.write(f"**{f.gig_title}**")
    if f.skills:
        st.write("Compétences déclarées : " + ", ".join(f.skills))
    if a:
        st.write(f"**Analyse des avis ({a['method']})** : {a['summary']}")
        cols = st.columns(3)
        for col, title, items in ((cols[0], "Points forts", a["strengths"]),
                                  (cols[1], "Points faibles", a["weaknesses"]),
                                  (cols[2], "Alertes", a["red_flags"])):
            col.write(f"**{title}**")
            for it in items or ["-"]:
                col.write(f"- {it}")
    else:
        st.caption("Pas encore analysé : lancez `python cli.py analyze`.")
    with st.expander(f"Avis récupérés ({len(f.reviews)})"):
        for r in f.reviews[:50]:
            st.write(f"**{r.rating if r.rating is not None else '?'}/5** {r.reviewer or ''} : {r.comment}")
