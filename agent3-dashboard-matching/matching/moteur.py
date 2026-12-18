"""Lecture des offres et des freelances, puis calcul des matches.

1. Chaque offre reçoit un métier (colonne domaine, sinon mots-clés).
2. Pour chaque offre, on garde les freelances du même métier dont la marge
   est positive.
3. Score de match /100 = POIDS_MARGE x score marge + POIDS_QUALITE x qualité.
   - score marge = 100 x taux de marge / marge cible, plafonné à 100 ;
   - qualité = score_competences du scraper (note, avis, niveau).
4. On garde les TOP_N meilleurs freelances par offre.
"""
import csv
from dataclasses import dataclass, field

from . import config, domaines
from .marge import Marge, calculer


@dataclass
class Offre:
    id: str
    titre: str
    description: str
    domaine: str
    budget_min: float | None
    budget_max: float | None
    devise: str
    type_prix: str              # forfait | heure
    heures_estimees: float | None
    plateforme: str
    url: str
    date: str = ""
    prix_client: float | None = None   # en USD, calculé
    probleme: str = ""                 # pourquoi l'offre n'est pas chiffrable


@dataclass
class Freelance:
    pseudo: str
    nom: str
    metier: str
    prix: float
    devise: str
    note: float | None
    nb_avis: int
    niveau: str
    pays: str
    qualite: float
    plateforme: str
    url: str


@dataclass
class Match:
    offre: Offre
    freelance: Freelance
    marge: Marge
    score_marge: float
    score: float
    rang: int = 0


@dataclass
class Resultat:
    offres: list[Offre]
    freelances: list[Freelance]
    matches: list[Match] = field(default_factory=list)


def _num(v):
    if v is None:
        return None
    v = str(v).strip().replace(",", ".").replace("$", "").replace("€", "")
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _lire_csv(chemin):
    with open(chemin, encoding="utf-8-sig", newline="") as fh:
        echantillon = fh.read(4096)
        fh.seek(0)
        sep = ";" if echantillon.count(";") > echantillon.count(",") else ","
        return list(csv.DictReader(fh, delimiter=sep))


def prix_client(offre, taux_usd=None):
    """Milieu de la fourchette de budget, converti en USD (choix validé)."""
    taux_usd = taux_usd or config.TAUX_USD
    bornes = [b for b in (offre.budget_min, offre.budget_max) if b]
    if not bornes:
        return None, "budget absent"
    prix = sum(bornes) / len(bornes)
    if offre.type_prix == "heure":
        if not offre.heures_estimees:
            return None, "tarif horaire sans durée estimée"
        prix *= offre.heures_estimees
    taux = taux_usd.get(offre.devise.upper())
    if taux is None:
        return None, f"devise {offre.devise} sans taux de conversion"
    return round(prix * taux, 2), ""


def charger_offres(chemin, taux_usd=None):
    offres = []
    for i, r in enumerate(_lire_csv(chemin), 1):
        type_prix = (r.get("type_prix") or "forfait").strip().lower()
        o = Offre(
            id=(r.get("id") or f"O{i:03d}").strip(),
            titre=(r.get("titre") or "").strip(),
            description=(r.get("description") or "").strip(),
            domaine="",
            budget_min=_num(r.get("budget_min")),
            budget_max=_num(r.get("budget_max")),
            devise=(r.get("devise") or "USD").strip().upper(),
            type_prix="heure" if type_prix.startswith("h") else "forfait",
            heures_estimees=_num(r.get("heures_estimees")),
            plateforme=(r.get("plateforme") or "").strip().lower(),
            url=(r.get("url") or "").strip(),
            date=(r.get("date") or "").strip(),
        )
        o.domaine = domaines.normaliser(r.get("domaine") or "") or domaines.classer(o.titre, o.description)
        o.prix_client, o.probleme = prix_client(o, taux_usd)
        offres.append(o)
    return offres


def charger_freelances(chemin, taux_usd=None):
    """Lit l'export CSV du scraper Fiverr (cli.py export)."""
    taux_usd = taux_usd or config.TAUX_USD
    vus, freelances = set(), []
    for r in _lire_csv(chemin):
        prix = _num(r.get("prix_min"))
        devise = (r.get("devise") or "USD").strip().upper()
        if prix is None or devise not in taux_usd:
            continue
        cle = (r.get("pseudo"), r.get("competence_principale"))
        if cle in vus:          # un même freelance peut sortir sur plusieurs recherches
            continue
        vus.add(cle)
        nb_avis = _num(r.get("nb_avis"))
        freelances.append(Freelance(
            pseudo=(r.get("pseudo") or "").strip(),
            nom=(r.get("nom") or r.get("pseudo") or "").strip(),
            metier=domaines.normaliser(r.get("competence_principale") or "") or domaines.NON_CLASSE,
            prix=round(prix * taux_usd[devise], 2),
            devise="USD",
            note=_num(r.get("note")),
            nb_avis=int(nb_avis or 0),
            niveau=(r.get("niveau") or "").strip(),
            pays=(r.get("pays") or "").strip(),
            qualite=_num(r.get("score_competences")) or 0.0,
            plateforme=(r.get("plateforme") or "fiverr").strip().lower(),
            url=(r.get("url") or "").strip(),
        ))
    return freelances


def matcher(offres, freelances, marge_cible=None, poids_marge=None, top_n=None,
            frais_vente=None, frais_achat=None):
    marge_cible = config.MARGE_CIBLE if marge_cible is None else marge_cible
    poids_marge = config.POIDS_MARGE if poids_marge is None else poids_marge
    top_n = config.TOP_N if top_n is None else top_n
    par_metier = {}
    for f in freelances:
        par_metier.setdefault(f.metier, []).append(f)

    matches = []
    for o in offres:
        if o.prix_client is None or o.domaine == domaines.NON_CLASSE:
            continue
        candidats = []
        for f in par_metier.get(o.domaine, []):
            m = calculer(o.prix_client, f.prix, o.plateforme, f.plateforme,
                         frais_vente_regles=frais_vente, frais_achat_regles=frais_achat)
            if m.marge <= 0:
                continue
            s_marge = min(100.0, 100.0 * m.taux / marge_cible) if marge_cible > 0 else 100.0
            score = poids_marge * s_marge + (1 - poids_marge) * f.qualite
            candidats.append(Match(o, f, m, round(s_marge, 1), round(score, 1)))
        candidats.sort(key=lambda x: (x.score, x.marge.marge), reverse=True)
        for rang, c in enumerate(candidats[:top_n], 1):
            c.rang = rang
            matches.append(c)
    return matches


def lancer(chemin_offres, chemin_freelances, **reglages):
    taux_usd = reglages.pop("taux_usd", None)
    offres = charger_offres(chemin_offres, taux_usd)
    freelances = charger_freelances(chemin_freelances, taux_usd)
    return Resultat(offres, freelances, matcher(offres, freelances, **reglages))
