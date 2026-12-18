"""Liste commune des métiers et classement d'une offre dans un métier.

Les métiers sont ceux du scraper Fiverr (colonne competence_principale).
Une offre est rangée dans le métier dont les mots-clés apparaissent le plus
dans son titre (compté double) et sa description.
"""
import re
import unicodedata

METIERS = {
    "Développeur WordPress": ["wordpress", "woocommerce", "elementor", "site vitrine", "wp"],
    "Développeur Shopify": ["shopify", "boutique en ligne", "e-commerce", "ecommerce", "online store"],
    "Graphiste (logo)": ["logo", "logotype"],
    "Graphiste (identité visuelle)": ["identité visuelle", "charte graphique", "branding", "brand identity",
                                      "carte de visite", "business card", "flyer", "affiche"],
    "Motion design": ["motion", "animation", "animated", "anime", "after effects", "explainer", "2d", "3d"],
    "Montage vidéo": ["montage", "video editing", "vidéo", "video", "youtube", "reels", "tiktok", "premiere"],
    "Référencement SEO": ["seo", "référencement", "backlink", "google ranking", "mots-clés", "keywords"],
    "Community manager": ["community", "réseaux sociaux", "social media", "instagram", "facebook",
                          "linkedin", "publications"],
    "Rédacteur": ["rédaction", "rédacteur", "article", "blog", "copywriting", "content writing",
                  "fiche produit", "texte"],
    "Traducteur": ["traduction", "traduire", "traducteur", "translation", "translate", "translator"],
}
NON_CLASSE = "Non classé"


def _norme(texte):
    texte = unicodedata.normalize("NFKD", (texte or "").lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


def _compte(mot, texte):
    return len(re.findall(r"(?<!\w)" + re.escape(_norme(mot)) + r"(?!\w)", texte))


def classer(titre, description=""):
    """Renvoie le métier le plus probable pour une offre, ou NON_CLASSE."""
    t, d = _norme(titre), _norme(description)
    scores = {}
    for metier, mots in METIERS.items():
        s = sum(2 * _compte(m, t) + _compte(m, d) for m in mots)
        if s:
            scores[metier] = s
    if not scores:
        return NON_CLASSE
    return max(scores, key=scores.get)


def normaliser(domaine):
    """Ramène un domaine fourni par un scraper au nom exact d'un métier, si possible."""
    n = _norme(domaine).strip()
    for metier in METIERS:
        if _norme(metier) == n:
            return metier
    return None
