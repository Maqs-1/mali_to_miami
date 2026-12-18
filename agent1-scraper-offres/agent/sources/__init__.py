"""Plateformes d'offres disponibles. Pour en ajouter une : une classe Source dans ce dossier,
puis une entrée ici, et ses frais de vente dans agent3-dashboard-matching/matching/config.py (FRAIS_VENTE)."""
from .freelancer import FreelancerSource

SOURCES = {
    FreelancerSource.name: FreelancerSource,
}
