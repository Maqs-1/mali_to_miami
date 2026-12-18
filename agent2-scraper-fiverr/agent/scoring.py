"""Scoring /100.

Score global = poids_prix × Score Prix + poids_compétences × Score Compétences (défaut 40 / 60).

Score Prix (0-100) : on compare chaque freelance aux autres de la MÊME recherche
(un logo à 20 $ et un site web à 500 $ ne se comparent pas). Le moins cher obtient ~100,
le plus cher ~0, selon son rang (percentile) : robuste aux prix extrêmes.

Score Compétences (0-100), moyenne pondérée de :
- Note corrigée (35 %) : moyenne bayésienne, pour qu'un 5,0 sur 3 avis ne batte pas
  un 4,9 sur 800 avis. 4,0/5 -> 0 point, 5,0/5 -> 100 points.
- Expérience (20 %) : nombre d'avis, échelle logarithmique (1 000 avis = 100).
- Niveau plateforme (15 %) : nouveau 20, niveau 1 45, niveau 2 70, top rated 90, pro 100.
- Analyse des avis et compétences (30 %) : note donnée par Claude (ou l'heuristique) en
  lisant les avis, la description et les compétences déclarées.
Un profil sans avis reçoit la note par défaut (4,5 -> 50 pts) et 0 en expérience :
l'absence de preuve n'est jamais récompensée. Si l'analyse des avis n'a pas été faite,
ses 30 % sont répartis sur les autres composantes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .models import Freelancer

LEVEL_POINTS = {"new": 20, "level_one": 45, "level_two": 70, "top_rated": 90, "pro": 100}

COMPETENCE_WEIGHTS = {"rating": 0.35, "experience": 0.20, "level": 0.15, "reviews": 0.30}

PRIOR_RATING = 4.5   # note "par défaut" vers laquelle on tire les profils avec peu d'avis
PRIOR_WEIGHT = 15    # équivaut à 15 avis fictifs à 4,5


@dataclass
class Score:
    key: str
    total: float
    price: float | None
    competence: float | None
    details: dict = field(default_factory=dict)


def bayesian_rating(rating: float | None, count: int) -> float:
    """Sans avis, on retombe sur la note "par défaut" (4,5) : pas de preuve = pas de bonus."""
    if rating is None or count <= 0:
        return PRIOR_RATING
    return (rating * count + PRIOR_RATING * PRIOR_WEIGHT) / (count + PRIOR_WEIGHT)


def price_scores(freelancers: list[Freelancer]) -> dict[str, float]:
    """Percentile inversé par recherche : 100 = le moins cher du groupe."""
    out: dict[str, float] = {}
    groups: dict[str, list[Freelancer]] = {}
    for f in freelancers:
        if f.price_min:
            groups.setdefault(f.query, []).append(f)
    for group in groups.values():
        prices = sorted(f.price_min for f in group)
        n = len(prices)
        for f in group:
            if n == 1:
                out[f.key] = 50.0
                continue
            below = sum(p < f.price_min for p in prices)
            equal = sum(p == f.price_min for p in prices)
            pct = (below + (equal - 1) / 2) / (n - 1)  # 0 = le moins cher, 1 = le plus cher
            out[f.key] = round(100 * (1 - pct), 1)
    return out


def competence_score(f: Freelancer, review_analysis: float | None) -> tuple[float, dict]:
    parts: dict[str, float] = {}
    br = bayesian_rating(f.rating, f.review_count)
    parts["rating"] = max(0.0, min(100.0, (br - 4.0) * 100))
    parts["experience"] = min(100.0, 100 * math.log10(f.review_count + 1) / 3)
    if f.level in LEVEL_POINTS:
        parts["level"] = LEVEL_POINTS[f.level]
    if review_analysis is not None:
        parts["reviews"] = float(review_analysis)
    wsum = sum(COMPETENCE_WEIGHTS[k] for k in parts)
    total = sum(COMPETENCE_WEIGHTS[k] * v for k, v in parts.items()) / wsum
    details = {k: round(v, 1) for k, v in parts.items()}
    details["note_bayesienne"] = round(br, 2)
    return round(total, 1), details


def score_all(freelancers: list[Freelancer], analyses: dict[str, dict] | None = None,
              w_price: float = 0.4, w_competence: float = 0.6) -> list[Score]:
    analyses = analyses or {}
    ps = price_scores(freelancers)
    out = []
    for f in freelancers:
        a = analyses.get(f.key)
        comp, details = competence_score(f, a["skill_score"] if a else None)
        price = ps.get(f.key)
        parts = [(w_price, price), (w_competence, comp)]
        parts = [(w, v) for w, v in parts if v is not None]
        wsum = sum(w for w, _ in parts)
        total = round(sum(w * v for w, v in parts) / wsum, 1) if wsum else 0.0
        out.append(Score(f.key, total, price, comp, details))
    return sorted(out, key=lambda s: s.total, reverse=True)
