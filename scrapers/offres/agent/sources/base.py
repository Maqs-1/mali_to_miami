"""Contrat commun à toutes les plateformes d'offres : chaque source sait chercher des offres."""
from __future__ import annotations

import abc
from typing import Iterator

from ..models import Offre


class Source(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def search(self, query: str, max_results: int) -> Iterator[Offre]:
        """Renvoie les offres actives qui correspondent au mot-clé."""

    def close(self) -> None:  # pragma: no cover
        pass
