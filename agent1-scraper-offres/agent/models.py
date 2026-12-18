"""Une offre de mission, au format attendu par le dashboard de matching (agent3-dashboard-matching/README.md)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

# Colonnes lues par le matching, dans l'ordre du README, puis colonnes d'information en plus.
COLONNES_MATCHING = ["id", "titre", "description", "domaine", "budget_min", "budget_max", "devise",
                     "type_prix", "heures_estimees", "plateforme", "date", "url"]
COLONNES_EN_PLUS = ["categorie", "competences", "nb_propositions", "devise_origine",
                    "budget_min_origine", "budget_max_origine", "recherche", "collecte_le"]
COLONNES = COLONNES_MATCHING + COLONNES_EN_PLUS


@dataclass
class Offre:
    id: str                         # ex. FL-40123456
    titre: str
    plateforme: str                 # fixe les frais de vente dans agent3-dashboard-matching/matching/config.py
    url: str = ""
    description: str = ""
    domaine: str = ""               # un des 10 métiers du matching, sinon vide
    categorie: str = ""             # grande famille donnée par la plateforme (tech, design…)
    competences: list[str] = field(default_factory=list)
    budget_min: float | None = None
    budget_max: float | None = None
    devise: str = "USD"
    type_prix: str = "forfait"      # forfait | heure
    heures_estimees: float | None = None
    date: str = ""                  # AAAA-MM-JJ, publication
    nb_propositions: int | None = None
    devise_origine: str = ""
    budget_min_origine: float | None = None
    budget_max_origine: float | None = None
    recherche: str = ""             # mot-clé qui a trouvé l'offre
    collecte_le: str = ""

    def ligne(self) -> dict:
        d = asdict(self)
        d["competences"] = ", ".join(self.competences)
        return {c: ("" if d[c] is None else d[c]) for c in COLONNES}
