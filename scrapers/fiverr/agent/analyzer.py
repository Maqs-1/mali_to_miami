"""Analyse des avis et des compétences -> score 0-100.

Deux méthodes :
- "claude" : Claude lit les avis, la description et les compétences, et rend un jugement
  structuré (score, compétences démontrées, points forts/faibles, signaux d'alerte).
  Nécessite des identifiants Anthropic (`ant auth login` ou ANTHROPIC_API_KEY).
- "heuristique" : gratuit et hors ligne, basé sur les notes des avis et des mots-clés.
  Moins fin, utile pour tester ou si l'API n'est pas configurée.
"""
from __future__ import annotations

import re
import statistics

from pydantic import BaseModel, Field

from .models import Freelancer

MODEL = "claude-opus-5-5"
MAX_REVIEWS = 40

SYSTEM = """Tu évalues des freelances pour un client qui veut recruter.
On te donne une offre (gig) avec sa description, les compétences déclarées et des avis clients.
Juge la compétence RÉELLE démontrée par les avis, pas le discours marketing de la description.
Barème du skill_score (0-100) :
- 90-100 : avis détaillés et unanimes sur la qualité, l'expertise, le respect des délais, clients qui reviennent.
- 70-89 : très bons retours, quelques réserves mineures.
- 50-69 : correct mais générique, peu de preuves d'expertise, ou retours mitigés.
- 0-49 : problèmes récurrents (délais, communication, qualité, révisions refusées) ou trop peu d'éléments.
Avec moins de 3 avis exploitables, ne dépasse pas 65 et dis-le dans le résumé.
Les signaux d'alerte sont des faits tirés des avis (retards, plagiat, sous-traitance, travail non livré…).
Réponds en français, de façon factuelle et concise."""


class ReviewAnalysis(BaseModel):
    skill_score: int = Field(description="Score de compétence 0-100 selon le barème")
    detected_skills: list[str] = Field(description="Compétences confirmées par les avis, max 8")
    strengths: list[str] = Field(description="Points forts, max 4, phrases courtes")
    weaknesses: list[str] = Field(description="Points faibles, max 4, phrases courtes")
    red_flags: list[str] = Field(description="Signaux d'alerte factuels, liste vide si aucun")
    summary: str = Field(description="Synthèse en 2 phrases maximum")


def _prompt(f: Freelancer) -> str:
    reviews = "\n".join(
        f"- [{r.rating if r.rating is not None else '?'}/5"
        f"{', client fidèle' if r.repeat_buyer else ''}"
        f"{', commande ' + r.order_price if r.order_price else ''}] {r.comment[:600]}"
        for r in f.reviews[:MAX_REVIEWS] if r.comment
    ) or "(aucun avis récupéré)"
    return (
        f"Plateforme : {f.source}\nMétier : {f.main_skill or f.query}\nTitre de l'offre : {f.gig_title}\n"
        f"Niveau : {f.level or 'inconnu'} | Note affichée : {f.rating} sur {f.review_count} avis\n"
        f"Compétences déclarées : {', '.join(f.skills) or 'non renseignées'}\n"
        f"Langues : {', '.join(f.languages) or 'non renseignées'}\n\n"
        f"Description :\n{f.description[:3000] or '(vide)'}\n\n"
        f"Avis clients ({min(len(f.reviews), MAX_REVIEWS)} sur {len(f.reviews)} récupérés) :\n{reviews}"
    )


def analyze_with_claude(f: Freelancer, client=None) -> dict:
    import anthropic

    client = client or anthropic.Anthropic()
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=4000,
        system=SYSTEM,
        messages=[{"role": "user", "content": _prompt(f)}],
        output_format=ReviewAnalysis,
        output_config={"effort": "low"},  # tâche de classement simple : effort bas suffit
        # En cas de refus du modèle, l'API relance automatiquement sur un modèle de repli.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"Analyse impossible pour {f.key} (stop_reason={response.stop_reason})")
    a = response.parsed_output.model_dump()
    a["skill_score"] = max(0, min(100, a["skill_score"]))
    a["method"] = "claude"
    return a


POSITIVE = re.compile(
    r"\b(excellent|amazing|outstanding|perfect|professional|expert|fast|quick|highly recommend|"
    r"exceeded|talented|great communication|on time|top|parfait|rapide|professionnel|recommande)\b", re.I)
NEGATIVE = re.compile(
    r"\b(late|delay|poor|bad|unprofessional|refund|plagiari[sz]|copied|never delivered|rude|"
    r"disappoint|waste|mistakes?|retard|décevant|mauvais|remboursement)\b", re.I)


def analyze_heuristic(f: Freelancer) -> dict:
    texts = [r.comment for r in f.reviews if r.comment]
    ratings = [r.rating for r in f.reviews if r.rating is not None]
    if not texts and not ratings:
        return {"method": "heuristique", "skill_score": 50, "summary": "Aucun avis récupéré.",
                "detected_skills": [], "strengths": [], "weaknesses": [], "red_flags": []}
    avg = statistics.mean(ratings) if ratings else (f.rating or 4.5)
    pos = sum(len(POSITIVE.findall(t)) for t in texts)
    neg = sum(len(NEGATIVE.findall(t)) for t in texts)
    detail = statistics.mean(min(len(t), 400) / 400 for t in texts) if texts else 0
    score = (avg - 3.5) / 1.5 * 70 + 15 * (pos / (pos + neg) if pos + neg else 0.5) + 15 * detail
    score -= 5 * neg
    if len(texts) < 3:
        score = min(score, 65)
    score = round(max(0.0, min(100.0, score)), 1)
    flags = [t[:140] for t in texts if NEGATIVE.search(t)][:3]
    skills_seen = [s for s in f.skills if any(s.lower() in t.lower() for t in texts)]
    return {
        "method": "heuristique",
        "skill_score": score,
        "detected_skills": skills_seen[:8],
        "strengths": [f"{pos} mention(s) positive(s) dans les avis"] if pos else [],
        "weaknesses": [f"{neg} mention(s) négative(s) dans les avis"] if neg else [],
        "red_flags": flags,
        "summary": f"Moyenne des avis lus {avg:.2f}/5 sur {len(ratings)} avis ; analyse par mots-clés.",
    }


_claude_unavailable = False


def analyze(f: Freelancer, method: str = "auto", client=None) -> dict:
    """method : "claude", "heuristique" ou "auto" (Claude, et l'heuristique s'il n'est pas disponible)."""
    global _claude_unavailable
    if method == "claude" or (method == "auto" and not _claude_unavailable):
        try:
            return analyze_with_claude(f, client)
        except Exception as e:  # identifiants absents, réseau, quota…
            if method == "claude":
                raise
            _claude_unavailable = True
            print(f"  Claude indisponible ({type(e).__name__}) : analyse heuristique pour la suite")
    return analyze_heuristic(f)
