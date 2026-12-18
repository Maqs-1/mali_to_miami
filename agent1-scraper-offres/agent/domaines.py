"""Range une offre dans l'un des 10 métiers du matching, à partir des compétences
déclarées par la plateforme (plus fiables que le texte libre).

Les noms de métiers doivent rester identiques à agent3-dashboard-matching/matching/domaines.py.
Si aucune compétence ne correspond, le domaine reste vide : le matching le
devinera par mots-clés, ou l'offre restera « Non classé » (utile plus tard,
quand d'autres sources de freelances couvriront le conseil, l'IA, etc.).
"""
from __future__ import annotations

import re
import unicodedata

# métier -> morceaux de noms de compétences (comparés sans accents ni majuscules)
METIERS = {
    "Développeur WordPress": ["wordpress", "woocommerce", "elementor"],
    "Développeur Shopify": ["shopify"],
    "Graphiste (logo)": ["logo design", "logo"],
    "Graphiste (identité visuelle)": ["branding", "brand identity", "corporate identity", "business cards",
                                      "flyer", "stationery design", "graphic design", "brochure"],
    "Motion design": ["motion graphics", "animation", "after effects", "explainer", "2d animation",
                      "3d animation"],
    "Montage vidéo": ["video editing", "video production", "video post-editing", "youtube", "premiere"],
    "Référencement SEO": ["seo", "search engine optimization", "link building", "backlink"],
    "Community manager": ["social media", "facebook marketing", "instagram", "linkedin", "tiktok",
                          "community management"],
    "Rédacteur": ["article writing", "content writing", "copywriting", "blog writing", "ghostwriting",
                  "article rewriting", "product descriptions", "creative writing"],
    "Traducteur": ["translation", "translator"],
}
# Compétences trop générales : elles comptent moitié moins.
GENERIQUES = ["graphic design"]
# En cas d'égalité, le métier le plus spécifique gagne (ordre de cette liste).
PRIORITE = list(METIERS)


def _norme(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", (texte or "").lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


def metier(competences: list[str], titre: str = "") -> str:
    """Métier le plus cité par les compétences ; un mot du titre compte double."""
    scores: dict[str, float] = {}
    for comp in competences:
        c = _norme(comp)
        poids = 0.5 if c in GENERIQUES else 1.0
        for m, morceaux in METIERS.items():
            if any(x in c for x in morceaux):
                scores[m] = scores.get(m, 0) + poids
    t = " " + re.sub(r"[^a-z0-9]+", " ", _norme(titre)) + " "
    for m, morceaux in METIERS.items():
        if any(f" {x} " in t for x in morceaux):
            scores[m] = scores.get(m, 0) + 2
    if not scores:
        return ""
    meilleur = max(scores.values())
    return next(m for m in PRIORITE if scores.get(m) == meilleur)
