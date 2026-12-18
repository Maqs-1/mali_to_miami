from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Review:
    rating: float | None
    comment: str
    reviewer: str | None = None
    country: str | None = None
    created_at: str | None = None
    repeat_buyer: bool = False       # client revenu commander : bon signal de compétence
    order_price: str | None = None   # fourchette de prix de la commande, ex. "$200-$400"


@dataclass
class Freelancer:
    """Un freelance tel que vu sur une plateforme, via une de ses offres (gig)."""

    source: str                      # "fiverr", plus tard "malt", "upwork"...
    username: str                    # identifiant unique sur la plateforme
    query: str                       # recherche qui l'a fait remonter (catégorie de comparaison)
    gig_url: str
    gig_title: str = ""
    display_name: str | None = None  # nom affiché sur la plateforme, ex. "Abhi C"
    full_name: str | None = None     # prénom + nom complets (page du gig)
    main_skill: str | None = None    # compétence principale, ex. "Montage vidéo"
    level: str | None = None         # new / level_one / level_two / top_rated / pro
    country: str | None = None
    rating: float | None = None      # note moyenne affichée (sur 5)
    review_count: int = 0
    price_min: float | None = None   # prix d'entrée (package le moins cher)
    price_max: float | None = None
    currency: str = "USD"
    delivery_days: int | None = None
    skills: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    description: str = ""
    reviews: list[Review] = field(default_factory=list)
    scraped_at: str = field(default_factory=now_iso)

    @property
    def name(self) -> str:
        """Nom à afficher : prénom + nom, sinon nom affiché sur la plateforme, sinon pseudo."""
        return self.full_name or self.display_name or self.username

    @property
    def key(self) -> str:
        return f"{self.source}:{self.username}"

    def to_dict(self) -> dict:
        return asdict(self)
