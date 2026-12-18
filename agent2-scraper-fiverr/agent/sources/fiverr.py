"""Source Fiverr.

Deux types de pages :
- page de recherche (/search/gigs?query=...) : ~48 gigs par page avec prix de départ, note,
  nombre d'avis, niveau, pays et nom affiché du vendeur. Rarement bloquée.
- page de gig (/<vendeur>/<gig>) : packages, description, compétences, nom complet du vendeur
  et ~10 avis rédigés. Protégée par l'anti-robot de Fiverr.

Les données sont lues dans le JSON que Fiverr intègre à ses pages (<script id="perseus-initial-props">
et les blocs schema.org application/ld+json), pas dans le HTML affiché : c'est plus stable.

Principes de collecte : rythme lent, cache disque de chaque page, et aucune technique de
contournement. Une vérification anti-robot est soit faite à la main, soit le gig est sauté.
"""
from __future__ import annotations

import hashlib
import random
import re
import time
from pathlib import Path
from typing import Iterator
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from ..models import Freelancer, Review
from .base import Source
from .jsonwalk import dicts_with, embedded_json, strings, to_float, walk

BASE = "https://www.fiverr.com"
SEARCH_URL = BASE + "/search/gigs?query={query}&page={page}"

LEVELS = {
    "level_one_seller": "level_one",
    "level_two_seller": "level_two",
    "top_rated_seller": "top_rated",
}

# Une page de blocage se reconnaît à son titre ou à sa boîte de challenge visible. Les pages
# normales contiennent aussi un <iframe id="px-captcha-modal"> caché : ce n'est pas un blocage.
BLOCK_TITLES = ("it needs a human touch", "access to this page has been denied", "access denied")
BLOCK_ELEMENT = re.compile(r'<div[^>]+id=["\']px-captcha["\']', re.I)


class BlockedError(RuntimeError):
    """Fiverr a affiché une vérification anti-robot."""


def is_blocked(html: str) -> bool:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    title = (m.group(1) if m else "").strip().lower()
    if any(t in title for t in BLOCK_TITLES):
        return True
    return bool(BLOCK_ELEMENT.search(html)) and "fiverr" not in title


# --------------------------------------------------------------------------- lecture des pages


def parse_search_html(html: str, query: str) -> list[Freelancer]:
    """Extrait les gigs d'une page de résultats de recherche."""
    found: dict[str, Freelancer] = {}
    for blob in embedded_json(BeautifulSoup(html, "html.parser")):
        for _, g in dicts_with(blob, "gig_id", "seller_name", "gig_url"):
            count = int(to_float(g.get("buying_review_rating_count")) or 0)
            f = Freelancer(
                source="fiverr",
                username=str(g["seller_name"]),
                query=query,
                gig_url=urljoin(BASE, str(g["gig_url"]).split("?")[0]),
                gig_title=str(g.get("title") or ""),
                display_name=g.get("seller_display_name"),
                level="pro" if g.get("is_pro") else LEVELS.get(g.get("seller_level"), "new"),
                country=g.get("seller_country"),
                rating=to_float(g.get("buying_review_rating")) if count else None,  # 0 = pas d'avis
                review_count=count,
                price_min=to_float(g.get("price_i")),
            )
            found.setdefault(f.key, f)
    return list(found.values())


def parse_gig_html(html: str, f: Freelancer) -> Freelancer:
    """Complète un profil avec la page du gig."""
    soup = BeautifulSoup(html, "html.parser")
    prices: list[float] = []
    days: list[int] = []
    reviews: dict[tuple, Review] = {}
    skills: list[str] = []
    languages: list[str] = []
    descriptions: list[str] = []
    seller_desc = ""

    for blob in embedded_json(soup):
        for key, d in walk(blob):
            if not isinstance(d, dict):
                continue

            # schema.org : nombre d'avis du gig et fourchette de prix
            if d.get("@type") == "Product":
                agg = d.get("aggregateRating") or {}
                f.rating = f.rating or to_float(agg.get("ratingValue"))  # la recherche a 2 décimales
                f.review_count = int(to_float(agg.get("reviewCount")) or f.review_count)
                offers = d.get("offers") or {}
                prices += [p for p in (to_float(offers.get("lowPrice")), to_float(offers.get("highPrice"))) if p]
                f.currency = offers.get("priceCurrency") or f.currency

            # Packages Basic / Standard / Premium : prix en cents, délai en heures
            elif key == "packageList" and isinstance(d.get("price"), (int, float)):
                prices.append(d["price"] / 100)
                if to_float(d.get("duration")):
                    days.append(max(1, round(to_float(d["duration"]) / 24)))

            # Avis clients
            elif isinstance(d.get("comment"), str) and "value" in d and "username" in d:
                r = Review(
                    rating=to_float(d["value"]),
                    comment=d["comment"].strip(),
                    reviewer=d.get("username"),
                    country=d.get("reviewer_country"),
                    created_at=d.get("created_at"),
                    repeat_buyer=str(d.get("repeat_buyer")).lower() == "true",
                    order_price=d.get("order_price_range_usd"),
                )
                reviews.setdefault((r.reviewer, r.comment[:80]), r)

            # Prénom + nom du vendeur : objet "user" dont "name" est son pseudo
            elif "fullName" in d and d.get("name") == f.username and str(d["fullName"]).strip():
                fn = str(d["fullName"]).strip()
                f.full_name = fn.title() if fn.isupper() or fn.islower() else fn

            # Carte vendeur : présentation et pays
            if key == "sellerCard":
                seller_desc = str(d.get("description") or "").strip()
                f.country = f.country or d.get("countryCode")

            if isinstance(d.get("description"), str):
                descriptions.append(d["description"])

        # Compétences : celles du vendeur, ses sous-catégories Pro, puis les tags du gig
        for key, v in walk(blob):
            if isinstance(v, list) and key in ("activeStructuredSkills", "proSubCategories", "tagsGigList"):
                skills += strings(v)
            elif isinstance(v, list) and key == "proficientLanguages":
                languages += strings(v)

    if prices:
        f.price_min, f.price_max = min(prices), max(prices)
    if days:
        f.delivery_days = min(days)
    if reviews:
        f.reviews = list(reviews.values())
    f.skills = strings(skills) or f.skills
    f.languages = strings(languages) or f.languages
    gig_desc = _strip_html(max(descriptions, key=len, default=""))  # la plus longue = celle du gig
    if seller_desc and seller_desc not in gig_desc:
        gig_desc += "\n\nPrésentation du vendeur : " + seller_desc
    f.description = gig_desc.strip()[:5000] or f.description
    return f


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", BeautifulSoup(s, "html.parser").get_text(" ")).strip()


# --------------------------------------------------------------------------- navigation


class FiverrSource(Source):
    name = "fiverr"

    def __init__(self, cache_dir="data/raw/fiverr", cdp_url: str | None = None,
                 profile_dir="data/browser-profile", headless=False,
                 min_delay=25.0, max_delay=45.0, interactive=True, use_cache=True):
        """
        cdp_url      : "http://localhost:9222" pour se brancher sur un Chrome lancé à la main
                       (recommandé : c'est le seul mode qui passe sur les pages de gig).
                       Sans cdp_url, Playwright ouvre son propre Chromium (suffit pour la recherche).
        interactive  : True = en cas de vérification, attendre qu'on la fasse à la main ;
                       False = lever BlockedError tout de suite.
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cdp_url = cdp_url
        self.profile_dir = profile_dir
        self.headless = headless
        self.min_delay, self.max_delay = min_delay, max_delay
        self.interactive = interactive and not headless
        self.use_cache = use_cache
        self._pw = self._ctx = self._page = None

    # -- navigateur
    def _ensure_browser(self):
        if self._page:
            return
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        if self.cdp_url:
            browser = self._pw.chromium.connect_over_cdp(self.cdp_url)
            self._ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            self._page = self._ctx.new_page()  # un onglet à nous, dans votre Chrome
        else:
            self._ctx = self._pw.chromium.launch_persistent_context(
                self.profile_dir, headless=self.headless, locale="en-US",
                viewport={"width": 1366, "height": 900})
            self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

    def close(self):
        # En mode Chrome branché, on ferme seulement notre onglet, jamais votre navigateur.
        closers = [self._page.close] if self.cdp_url and self._page else []
        if not self.cdp_url and self._ctx:
            closers.append(self._ctx.close)
        if self._pw:
            closers.append(self._pw.stop)
        for close in closers:
            try:
                close()
            except Exception:  # fenêtre déjà fermée à la main
                pass
        self._pw = self._ctx = self._page = None

    # -- téléchargement avec cache
    def fetch(self, url: str) -> str:
        cache = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".html")
        if self.use_cache and cache.exists():
            return cache.read_text(encoding="utf-8")

        self._ensure_browser()
        time.sleep(random.uniform(self.min_delay, self.max_delay))
        self._page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        self._page.wait_for_timeout(random.randint(1500, 3500))
        html = self._page.content()

        for attempt in range(1, 4):
            if not is_blocked(html):
                break
            self._save_blocked(url, html)
            if not self.interactive or attempt == 3:
                raise BlockedError(f"vérification anti-robot sur {url}")
            input(f"\n[!] Vérification demandée sur {url}\n"
                  "    Faites-la dans l'onglet, attendez que la page s'affiche entièrement (sans recharger),\n"
                  "    puis appuyez sur Entrée (Ctrl+C pour arrêter)… ")
            self._page.wait_for_timeout(3000)  # on relit l'onglet ; recharger relancerait une vérification
            html = self._page.content()

        cache.write_text(html, encoding="utf-8")
        return html

    def _save_blocked(self, url: str, html: str):
        d = self.cache_dir / "_bloquees"
        d.mkdir(exist_ok=True)
        path = d / f"{hashlib.sha1(url.encode()).hexdigest()[:12]}-{int(time.time())}.html"
        path.write_text(html, encoding="utf-8")
        print(f"    page de blocage gardée pour diagnostic : {path}")

    # -- interface Source
    def search(self, query: str, max_results: int = 48, max_pages: int = 1) -> Iterator[Freelancer]:
        keys: set[str] = set()
        for page in range(1, max_pages + 1):
            results = parse_search_html(self.fetch(SEARCH_URL.format(query=quote_plus(query), page=page)), query)
            results = [f for f in results if f.key not in keys]
            if not results:
                return
            for f in results:
                keys.add(f.key)
                yield f
                if len(keys) >= max_results:
                    return

    def enrich(self, freelancer: Freelancer) -> Freelancer:
        return parse_gig_html(self.fetch(freelancer.gig_url), freelancer)
