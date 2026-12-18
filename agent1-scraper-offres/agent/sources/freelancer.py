"""Freelancer.com, via son API publique en lecture (pas de compte ni de navigateur).

Point d'entrée : GET https://www.freelancer.com/api/projects/0.1/projects/active/
Documentation : https://developers.freelancer.com/docs/projects/projects

On reste poli : une requête à la fois, une pause entre deux pages, un arrêt
net si l'API répond 429 (trop de requêtes) ou refuse l'accès.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timezone
from typing import Iterator

import requests

from ..domaines import metier
from ..models import Offre
from .base import Source

API = "https://www.freelancer.com/api/projects/0.1/projects/active/"
SITE = "https://www.freelancer.com/projects/"
PAR_PAGE = 50                      # l'API accepte jusqu'à 100
USER_AGENT = "mali-to-miami/0.1 (projet etudiant de webscraping)"


class ApiError(RuntimeError):
    """L'API refuse ou limite : on arrête plutôt que d'insister."""


class FreelancerSource(Source):
    name = "freelancer"

    def __init__(self, min_delay: float = 1.5, max_delay: float = 3.0, heures_defaut: float = 20,
                 session: requests.Session | None = None):
        self.min_delay, self.max_delay = min_delay, max_delay
        self.heures_defaut = heures_defaut
        self.http = session or requests.Session()
        self.http.headers["User-Agent"] = USER_AGENT

    # ------------------------------------------------------------------ réseau

    def _page(self, query: str, offset: int, limit: int) -> dict:
        params = {"query": query, "limit": limit, "offset": offset, "full_description": "true",
                  "job_details": "true", "compact": "true", "sort_field": "time_updated"}
        r = self.http.get(API, params=params, timeout=30)
        if r.status_code in (401, 403, 429):
            raise ApiError(f"HTTP {r.status_code} : l'API refuse ou limite les requêtes")
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "success":
            raise ApiError(data.get("message") or "réponse inattendue de l'API")
        return data.get("result") or {}

    def search(self, query: str, max_results: int = 100) -> Iterator[Offre]:
        offset, vus = 0, 0
        while vus < max_results:
            if offset:
                time.sleep(random.uniform(self.min_delay, self.max_delay))
            result = self._page(query, offset, min(PAR_PAGE, max_results - vus))
            projets = result.get("projects") or []
            for p in projets:
                o = self.parse(p)
                o.recherche = query
                yield o
            vus += len(projets)
            offset += len(projets)
            if not projets or offset >= (result.get("total_count") or 0):
                break

    # ------------------------------------------------------------------ lecture

    def parse(self, p: dict) -> Offre:
        """Transforme un projet de l'API en Offre au format du matching."""
        jobs = p.get("jobs") or []
        competences = [j.get("name", "") for j in jobs if j.get("name")]
        categories = [(j.get("category") or {}).get("name") for j in jobs]
        categorie = next((c for c in categories if c), "")

        cur = p.get("currency") or {}
        code = (cur.get("code") or "USD").upper()
        budget = p.get("budget") or {}
        bmin, bmax = _num(budget.get("minimum")), _num(budget.get("maximum"))
        # Le matching calcule en USD : on convertit avec le taux fourni par Freelancer
        # (exchange_rate = valeur d'une unité en USD) et on garde le montant d'origine.
        taux = _num(cur.get("exchange_rate"))
        devise, min_usd, max_usd = code, bmin, bmax
        if code != "USD" and taux:
            devise = "USD"
            min_usd = round(bmin * taux, 2) if bmin is not None else None
            max_usd = round(bmax * taux, 2) if bmax is not None else None

        horaire = p.get("type") == "hourly"
        heures = None
        if horaire:
            engagement = ((p.get("hourly_project_info") or {}).get("commitment") or {})
            heures = _num(engagement.get("hours")) or self.heures_defaut

        ts = p.get("time_submitted")
        date = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else ""
        seo = p.get("seo_url") or ""
        bids = (p.get("bid_stats") or {}).get("bid_count")

        return Offre(
            id=f"FL-{p.get('id')}",
            titre=(p.get("title") or "").strip(),
            description=" ".join((p.get("description") or p.get("preview_description") or "").split()),
            plateforme=self.name,
            url=SITE + seo if seo else "",
            domaine=metier(competences, p.get("title") or ""),
            categorie=categorie,
            competences=competences,
            budget_min=min_usd, budget_max=max_usd, devise=devise,
            type_prix="heure" if horaire else "forfait",
            heures_estimees=heures,
            date=date,
            nb_propositions=bids,
            devise_origine=code, budget_min_origine=bmin, budget_max_origine=bmax,
            collecte_le=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        )


def _num(v):
    try:
        return float(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None
