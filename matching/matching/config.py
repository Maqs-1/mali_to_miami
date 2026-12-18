"""Hypothèses de calcul : frais, marge cible et poids du score.

Les frais viennent du classeur de pilotage (onglet Tarifs, barèmes consultés
le 17/12/2026). Pour ajouter une plateforme d'offres, ajoutez une entrée dans
FRAIS_VENTE avec ses frais réels.
"""

# Frais prélevés sur le prix payé par le client, par plateforme d'offres.
# taux : part du prix client ; minimum : montant plancher en USD.
FRAIS_VENTE = {
    "freelancer": {"taux": 0.10, "minimum": 5.0},
}
# Plateforme utilisée quand une offre vient d'une source inconnue.
FRAIS_VENTE_DEFAUT = "freelancer"

# Frais d'achat d'une commande sur Fiverr (côté acheteur).
FRAIS_ACHAT = {
    "fiverr": {"taux": 0.055, "supplement": 3.5, "seuil": 200.0},
}

# Conversion vers l'USD, devise de calcul. À mettre à jour avant usage réel.
TAUX_USD = {"USD": 1.0}

MARGE_CIBLE = 0.40          # 40 % du prix client
POIDS_MARGE = 0.5           # choix validé : équilibre marge / qualité
POIDS_QUALITE = 0.5
TOP_N = 3                   # freelances proposés par offre
