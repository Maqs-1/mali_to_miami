import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cli  # noqa: E402
from agent.domaines import metier  # noqa: E402
from agent.models import COLONNES_MATCHING  # noqa: E402
from agent.sources.freelancer import ApiError, FreelancerSource  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "freelancer_active.json")


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, data, status=200):
        self.data, self.status, self.headers, self.calls = data, status, {}, []

    def get(self, url, params=None, timeout=None):
        self.calls.append(params)
        return FakeResponse(self.data, self.status)


def source(status=200):
    data = json.load(open(FIXTURE, encoding="utf-8"))
    return FreelancerSource(min_delay=0, max_delay=0, session=FakeSession(data, status))


def test_parse_forfait_usd():
    o = list(source().search("logo", 10))[0]
    assert o.id == "FL-40123456"
    assert o.domaine == "Graphiste (logo)"
    assert (o.budget_min, o.budget_max, o.devise, o.type_prix) == (30, 250, "USD", "forfait")
    assert o.description == "Need a minimalist vector logo for my coffee shop."
    assert o.url == "https://www.freelancer.com/projects/logo-design/logo-for-coffee-brand"
    assert o.nb_propositions == 12 and o.recherche == "logo"
    assert o.date == "2026-12-18"


def test_parse_heure_convertit_en_usd():
    o = list(source().search("video", 10))[1]
    assert o.domaine == "Montage vidéo"
    assert o.type_prix == "heure" and o.heures_estimees == 15
    assert (o.devise, o.budget_min, o.budget_max) == ("USD", 11.0, 22.0)
    assert (o.devise_origine, o.budget_min_origine) == ("EUR", 10)


def test_hors_metiers_garde_domaine_vide():
    o = list(source().search("ai", 10))[2]
    assert o.domaine == "" and o.categorie == "Websites, IT & Software"
    assert o.budget_min == 750 and o.budget_max is None


def test_metier_priorite():
    assert metier(["Logo Design", "Graphic Design"]) == "Graphiste (logo)"
    assert metier(["WordPress", "PHP"]) == "Développeur WordPress"
    assert metier(["Python"]) == ""
    assert metier(["Graphic Design", "Banner Design", "Logo Design", "Branding"],
                  "Modern Logo and Banner Design") == "Graphiste (logo)"


def test_api_refuse():
    try:
        list(source(status=429).search("logo", 10))
    except ApiError:
        return
    raise AssertionError("429 doit arrêter la collecte")


def test_csv_au_format_matching(tmp_path):
    out = tmp_path / "offres.csv"
    cli.write_csv(str(out), source().search("x", 10))
    with open(out, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=","))
    assert len(rows) == 3
    assert list(rows[0])[:len(COLONNES_MATCHING)] == COLONNES_MATCHING
    assert rows[0]["plateforme"] == "freelancer"
