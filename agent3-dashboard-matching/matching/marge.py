"""Calcul de la marge d'un match, selon les règles du classeur de pilotage.

marge = prix client - frais de vente - achat - autres coûts
"""
from dataclasses import dataclass

from . import config


@dataclass
class Marge:
    prix_client: float
    frais_vente: float
    achat: float
    autres_couts: float
    marge: float
    taux: float          # marge / prix client


def frais_vente(prix_client, plateforme, frais=None):
    frais = frais or config.FRAIS_VENTE
    regle = frais.get((plateforme or "").lower()) or frais[config.FRAIS_VENTE_DEFAUT]
    return round(max(prix_client * regle["taux"], regle["minimum"]), 2)


def cout_achat(tarif, plateforme="fiverr", frais=None):
    """Prix réellement payé au freelance, frais d'achat compris."""
    frais = frais or config.FRAIS_ACHAT
    regle = frais.get((plateforme or "").lower(), frais["fiverr"])
    supplement = regle["supplement"] if tarif < regle["seuil"] else 0.0
    return round(tarif * (1 + regle["taux"]) + supplement, 2)


def calculer(prix_client, tarif_freelance, plateforme_offre, plateforme_freelance="fiverr",
             autres_couts=0.0, frais_vente_regles=None, frais_achat_regles=None):
    fv = frais_vente(prix_client, plateforme_offre, frais_vente_regles)
    achat = cout_achat(tarif_freelance, plateforme_freelance, frais_achat_regles)
    m = round(prix_client - fv - achat - autres_couts, 2)
    taux = m / prix_client if prix_client else 0.0
    return Marge(prix_client, fv, achat, autres_couts, m, round(taux, 4))
