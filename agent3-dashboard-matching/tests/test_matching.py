from pathlib import Path

import pytest

from matching import domaines, marge, moteur

ICI = Path(__file__).parent
EXEMPLE = ICI.parent / "data" / "offres_exemple.csv"
FREELANCES = ICI / "fixtures" / "freelances.csv"


def test_marge_reprend_exemple_du_classeur():
    # M001 : prix client 65 $, forfait Fiverr 20 $ -> 33,90 $ (52,2 %)
    m = marge.calculer(65, 20, "freelancer")
    assert m.frais_vente == 6.5
    assert m.achat == 24.6
    assert m.marge == 33.9
    assert m.taux == pytest.approx(0.5215, abs=1e-4)


def test_frais_minimum_et_seuil_fiverr():
    assert marge.frais_vente(20, "freelancer") == 5.0           # minimum 5 $
    assert marge.cout_achat(250) == round(250 * 1.055, 2)        # pas de supplément au-delà de 200 $
    assert marge.frais_vente(100, "plateforme-inconnue") == 10.0  # règle par défaut


@pytest.mark.parametrize("titre,attendu", [
    ("Logo minimaliste pour une marque de café", "Graphiste (logo)"),
    ("Site vitrine WordPress", "Développeur WordPress"),
    ("Animation 2D explainer video", "Motion design"),
    ("Montage vidéo YouTube", "Montage vidéo"),
    ("Traduction français anglais", "Traducteur"),
    ("Saisie de données dans un tableur", domaines.NON_CLASSE),
])
def test_classement_des_offres(titre, attendu):
    assert domaines.classer(titre) == attendu


def test_prix_client_milieu_et_horaire():
    offres = {o.id: o for o in moteur.charger_offres(EXEMPLE)}
    assert offres["T001"].prix_client == 65.0                 # milieu de 50-80
    assert offres["T011"].prix_client == 200.0                # 20 $/h x 10 h
    assert offres["T012"].prix_client is None and "durée" in offres["T012"].probleme
    assert offres["T014"].prix_client is None and "EUR" in offres["T014"].probleme
    assert offres["T006"].domaine == "Référencement SEO"      # domaine fourni par le scraper


def test_matches_classes_et_filtres():
    res = moteur.lancer(EXEMPLE, FREELANCES)
    assert len(res.freelances) == 4                           # doublon de Dan retiré
    logo = [m for m in res.matches if m.offre.id == "T001"]
    assert [m.freelance.pseudo for m in logo] == ["alice", "bob"]   # Carla : marge négative
    assert all(m.marge.marge > 0 for m in res.matches)
    # Alice : marge 52 % -> score marge plafonné à 100, qualité 90 -> 95
    assert logo[0].score == 95.0 and logo[0].rang == 1


def test_poids_reglables():
    offres = moteur.charger_offres(EXEMPLE)
    fl = moteur.charger_freelances(FREELANCES)
    tout_qualite = moteur.matcher(offres, fl, poids_marge=0.0)
    assert [m for m in tout_qualite if m.offre.id == "T001"][0].score == 90.0
