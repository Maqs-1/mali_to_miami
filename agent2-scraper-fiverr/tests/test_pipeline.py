"""Tests hors ligne. Les pages d'exemple reprennent la structure des vraies pages Fiverr
(données JSON « perseus-initial-props » et schema.org), avec des données fictives."""
from pathlib import Path

import pytest

from agent import db
from agent.analyzer import analyze_heuristic
from agent.scoring import bayesian_rating, score_all
from agent.sources.fiverr import is_blocked, parse_gig_html, parse_search_html

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def search():
    return parse_search_html((FIX / "search.html").read_text(encoding="utf-8"), "logo design")


@pytest.fixture
def alice(search):
    return parse_gig_html((FIX / "gig.html").read_text(encoding="utf-8"), search[0])


def test_search_page(search):
    assert [f.username for f in search] == ["alice_design", "bob_studio", "carla_brand", "dan_new"]
    a = search[0]
    assert a.gig_url == "https://www.fiverr.com/alice_design/design-a-modern-minimalist-logo"
    assert (a.display_name, a.level, a.country, a.rating, a.review_count, a.price_min) == \
        ("Alice D", "level_two", "FR", 4.9, 812, 45.0)
    assert search[2].level == "pro"
    assert search[3].level == "new" and search[3].rating is None  # 0 avis : pas de note


def test_gig_page(alice):
    assert alice.full_name == "Alice Dupont" and alice.name == "Alice Dupont"
    assert (alice.price_min, alice.price_max, alice.delivery_days) == (45.0, 180.0, 1)
    assert alice.rating == 4.9 and alice.review_count == 815
    assert alice.skills == ["Logo design", "Branding", "minimalist logo"]
    assert alice.languages == ["fr", "en"]
    assert alice.description.startswith("I am a graphic designer")
    assert "Graphiste indépendante" in alice.description
    assert len(alice.reviews) == 3
    assert alice.reviews[0].repeat_buyer and alice.reviews[0].order_price == "$50-$100"
    assert not alice.reviews[1].repeat_buyer


def test_block_detection():
    assert is_blocked((FIX / "blocked.html").read_text())
    assert not is_blocked((FIX / "gig.html").read_text(encoding="utf-8"))  # iframe caché : pas un blocage


def test_bayesian_rating():
    assert bayesian_rating(5.0, 3) < bayesian_rating(4.9, 800)


def test_database_roundtrip_and_merge(tmp_path, search, alice):
    conn = db.connect(tmp_path / "t.db")
    alice.main_skill = "Graphiste (logo)"
    db.upsert_freelancer(conn, alice)
    # Une recherche relancée (données partielles) ne doit rien effacer
    partial = parse_search_html((FIX / "search.html").read_text(encoding="utf-8"), "autre recherche")[0]
    partial.main_skill = "Autre"
    db.upsert_freelancer(conn, partial)
    [back] = db.load_freelancers(conn)
    assert back.full_name == "Alice Dupont" and back.skills == alice.skills
    assert back.gig_url == alice.gig_url
    assert back.main_skill == "Graphiste (logo)" and back.query == "logo design"
    assert len(back.reviews) == 3 and back.reviews[0].repeat_buyer


def test_scoring(tmp_path, search, alice):
    conn = db.connect(tmp_path / "t.db")
    search[0] = alice
    for f in search:
        db.upsert_freelancer(conn, f)
        db.save_analysis(conn, f.key, analyze_heuristic(f))
    scores = {s.key: s for s in score_all(db.load_freelancers(conn), db.load_analyses(conn))}
    assert all(0 <= s.total <= 100 for s in scores.values())
    assert scores["fiverr:dan_new"].price == 100 and scores["fiverr:carla_brand"].price == 0
    # 812 avis à 4,9 battent 3 avis à 5,0 ; un profil sans avis n'a pas de bonus
    assert scores["fiverr:alice_design"].competence > scores["fiverr:bob_studio"].competence
    assert scores["fiverr:dan_new"].competence < scores["fiverr:bob_studio"].competence
