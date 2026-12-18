"""Contrat commun à tous les sites : chaque source sait chercher puis enrichir un profil."""
from __future__ import annotations

import abc
from typing import Iterator

from ..models import Freelancer


class Source(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def search(self, query: str, max_results: int) -> Iterator[Freelancer]:
        """Renvoie des profils partiels depuis la page de résultats."""

    @abc.abstractmethod
    def enrich(self, freelancer: Freelancer) -> Freelancer:
        """Complète un profil depuis sa page détaillée (prix, avis, compétences)."""

    def close(self) -> None:  # pragma: no cover
        pass
