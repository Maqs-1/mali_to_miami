"""Stockage SQLite (data/freelances.db) : un fichier, aucun serveur, lu par le dashboard."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import fields
from pathlib import Path

from .models import Freelancer, Review

LIST_FIELDS = ("skills", "languages")
FREELANCER_COLS = [f.name for f in fields(Freelancer) if f.name != "reviews"]
REVIEW_COLS = [f.name for f in fields(Review)]
ANALYSIS_LISTS = ("detected_skills", "strengths", "weaknesses", "red_flags")

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS freelancers (
    key TEXT PRIMARY KEY,
    {", ".join(f"{c} {'INTEGER' if c in ('review_count', 'delivery_days') else 'REAL' if c in ('rating', 'price_min', 'price_max') else 'TEXT'}" for c in FREELANCER_COLS)}
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    freelancer_key TEXT NOT NULL REFERENCES freelancers(key) ON DELETE CASCADE,
    {", ".join(f"{c} {'REAL' if c == 'rating' else 'TEXT'}" for c in REVIEW_COLS)}
);
CREATE TABLE IF NOT EXISTS analyses (
    freelancer_key TEXT PRIMARY KEY REFERENCES freelancers(key) ON DELETE CASCADE,
    method TEXT,          -- "claude" ou "heuristique"
    skill_score REAL,     -- 0-100 : compétence démontrée par les avis
    detected_skills TEXT, strengths TEXT, weaknesses TEXT, red_flags TEXT,  -- listes JSON
    summary TEXT,
    analyzed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_reviews_key ON reviews(freelancer_key);
"""

# Champs mis à jour quand un profil déjà connu est revu. La recherche d'origine et la
# compétence principale ne changent pas : elles servent à comparer les profils entre eux.
KEEP_FIRST = ("source", "username", "query", "main_skill")


def connect(path: str | Path = "data/freelances.db") -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _add_missing_columns(conn, "freelancers", FREELANCER_COLS)
    _add_missing_columns(conn, "reviews", REVIEW_COLS)
    return conn


def _add_missing_columns(conn, table, wanted):
    """Met à niveau une base créée par une version précédente."""
    have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    for col in wanted:
        if col not in have:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col}")


def upsert_freelancer(conn: sqlite3.Connection, f: Freelancer) -> None:
    row = {c: getattr(f, c) for c in FREELANCER_COLS}
    for c in LIST_FIELDS:
        row[c] = json.dumps(row[c], ensure_ascii=False)
    cols = ["key", *FREELANCER_COLS]
    # Une valeur vide ne remplace jamais une valeur connue (ex. une recherche relancée après
    # la lecture du gig ne doit pas effacer les compétences ni la description).
    # Un vendeur trouvé par une autre recherche garde son gig d'origine : on complète seulement les vides.
    existing = conn.execute("SELECT query FROM freelancers WHERE key = ?", (f.key,)).fetchone()
    other_search = existing is not None and existing["query"] != f.query

    def merged(c):
        new = f"NULLIF(NULLIF(excluded.{c}, ''), '[]')"
        keep = c in KEEP_FIRST or other_search
        return f"{c}=COALESCE({c}, {new})" if keep else f"{c}=COALESCE({new}, {c})"
    updates = ", ".join(merged(c) for c in FREELANCER_COLS)
    conn.execute(
        f"INSERT INTO freelancers ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)}) "
        f"ON CONFLICT(key) DO UPDATE SET {updates}",
        {"key": f.key, **row},
    )
    if f.reviews:
        conn.execute("DELETE FROM reviews WHERE freelancer_key = ?", (f.key,))
        conn.executemany(
            f"INSERT INTO reviews (freelancer_key, {', '.join(REVIEW_COLS)}) "
            f"VALUES (?, {', '.join('?' * len(REVIEW_COLS))})",
            [(f.key, *(getattr(r, c) for c in REVIEW_COLS)) for r in f.reviews],
        )
    conn.commit()


def load_freelancers(conn: sqlite3.Connection, query: str | None = None) -> list[Freelancer]:
    reviews: dict[str, list[Review]] = {}
    for r in conn.execute("SELECT * FROM reviews ORDER BY id"):
        d = {c: r[c] for c in REVIEW_COLS}
        d["repeat_buyer"] = bool(d["repeat_buyer"]) and d["repeat_buyer"] not in ("0", "False")
        reviews.setdefault(r["freelancer_key"], []).append(Review(**d))

    sql, args = "SELECT * FROM freelancers", ()
    if query:
        sql, args = sql + " WHERE query = ?", (query,)
    out = []
    for row in conn.execute(sql, args):
        d = {c: row[c] for c in FREELANCER_COLS}
        for c in LIST_FIELDS:
            d[c] = json.loads(d[c] or "[]")
        d["review_count"] = d["review_count"] or 0
        d["description"] = d["description"] or ""
        f = Freelancer(**d)
        f.reviews = reviews.get(f.key, [])
        out.append(f)
    return out


def save_analysis(conn: sqlite3.Connection, key: str, a: dict) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO analyses VALUES (?,?,?,?,?,?,?,?,datetime('now'))",
        (key, a["method"], a["skill_score"],
         *(json.dumps(a.get(k, []), ensure_ascii=False) for k in ANALYSIS_LISTS),
         a.get("summary", "")),
    )
    conn.commit()


def load_analyses(conn: sqlite3.Connection) -> dict[str, dict]:
    out = {}
    for row in conn.execute("SELECT * FROM analyses"):
        d = dict(row)
        for k in ANALYSIS_LISTS:
            d[k] = json.loads(d[k] or "[]")
        out[d["freelancer_key"]] = d
    return out
