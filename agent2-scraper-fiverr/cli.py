"""Ligne de commande.

  python cli.py bulk                                  collecte rapide : pages de recherche de recherches.txt
  python cli.py scrape "logo design" --cdp URL        collecte détaillée : pages de gig (avis, compétences)
  python cli.py check "logo design" --cdp URL         test court : quels champs sont bien remplis ?
  python cli.py analyze                               analyse des avis (Claude, sinon heuristique)
  python cli.py rank --query "logo design"            classement /100 dans le terminal
  python cli.py export freelances.csv                 export CSV (s'ouvre dans Excel)
  streamlit run dashboard.py                          dashboard
"""
from __future__ import annotations

import argparse
import csv
import time

from agent import db
from agent.analyzer import analyze
from agent.scoring import score_all
from agent.sources import SOURCES
from agent.sources.fiverr import BlockedError

PROFILES_PER_PAGE = 48


def make_source(args, interactive=True):
    return SOURCES[args.source](cdp_url=args.cdp, headless=args.headless, interactive=interactive,
                                min_delay=args.min_delay, max_delay=args.max_delay)


def read_searches(path: str) -> list[tuple[str, str]]:
    """recherches.txt : une ligne par recherche, « mot-clé ; compétence principale »."""
    out = []
    for line in open(path, encoding="utf-8-sig"):
        line = line.strip()
        if line and not line.startswith("#"):
            kw, _, skill = line.partition(";")
            out.append((kw.strip(), skill.strip() or kw.strip()))
    return out


# --------------------------------------------------------------------------- collecte


def cmd_bulk(args):
    conn = db.connect(args.db)
    source = make_source(args, interactive=False)
    total = 0
    try:
        for kw, skill in read_searches(args.file):
            n = 0
            try:
                for f in source.search(kw, max_results=args.pages * PROFILES_PER_PAGE, max_pages=args.pages):
                    f.main_skill = skill
                    db.upsert_freelancer(conn, f)
                    n += 1
            except BlockedError as e:
                print(f"  bloqué ({e}) : recherche suivante")
            total += n
            print(f"{kw:<28} {skill:<30} {n:>4} profils")
    finally:
        source.close()
    print(f"\nTerminé : {total} profils dans {args.db}")


def cmd_scrape(args):
    conn = db.connect(args.db)
    source = make_source(args, interactive=not args.auto)
    n, skipped, blocks_in_a_row, enrich = 0, 0, 0, True
    try:
        for f in source.search(args.query, max_results=args.max,
                               max_pages=-(-args.max // PROFILES_PER_PAGE)):
            f.main_skill = args.skill
            if enrich:
                try:
                    f = source.enrich(f)
                    blocks_in_a_row = 0
                except BlockedError:
                    if not args.auto:
                        raise
                    # Mode sans surveillance : on garde les données de recherche et on continue.
                    # Le gig sera lu au prochain lancement (les pages déjà lues sont en cache).
                    skipped += 1
                    blocks_in_a_row += 1
                    if blocks_in_a_row >= 3:
                        print("  3 blocages d'affilée : on finit avec les seules données de recherche.")
                        enrich = False
                    else:
                        print(f"  gig bloqué, pause de {args.cooldown} s")
                        time.sleep(args.cooldown)
            db.upsert_freelancer(conn, f)
            n += 1
            print(f"[{n}] {f.name[:28]:<28} {f.price_min or '?':>6} {f.currency}  "
                  f"{f.rating or '-'}★ ({f.review_count} avis, {len(f.reviews)} lus)  {f.gig_title[:40]}")
    except BlockedError as e:
        print(f"\nArrêt : {e}")
    finally:
        source.close()
    print(f"\nTerminé : {n} profils dans {args.db}")
    if skipped:
        print(f"{skipped} gig(s) bloqués : relancez la même commande plus tard pour les compléter.")


def cmd_check(args):
    """Test court sur quelques gigs : affiche le taux de remplissage de chaque champ."""
    source = make_source(args)
    profiles = []
    try:
        for f in source.search(args.query, max_results=args.n):
            f = source.enrich(f)
            profiles.append(f)
            print(f"  ok {f.name}")
    except BlockedError as e:
        print(f"Bloqué : {e}")
    finally:
        source.close()

    checks = {
        "nom complet": lambda f: bool(f.full_name), "prix": lambda f: f.price_min is not None,
        "note": lambda f: f.rating is not None, "nb d'avis": lambda f: f.review_count > 0,
        "niveau": lambda f: bool(f.level), "pays": lambda f: bool(f.country),
        "avis rédigés": lambda f: bool(f.reviews), "compétences": lambda f: bool(f.skills),
        "description": lambda f: len(f.description) > 100,
    }
    print(f"\n{len(profiles)} profil(s) pour « {args.query} »")
    for label, ok in checks.items():
        print(f"  {label:<14} {sum(map(ok, profiles))}/{len(profiles)}")


# --------------------------------------------------------------------------- analyse et sorties


def cmd_analyze(args):
    conn = db.connect(args.db)
    done = db.load_analyses(conn)
    todo = [f for f in db.load_freelancers(conn, args.query)
            if (args.force or f.key not in done) and (f.reviews or args.all)]
    print(f"{len(todo)} profil(s) à analyser (méthode : {args.method})")
    for i, f in enumerate(todo, 1):
        a = analyze(f, args.method)
        db.save_analysis(conn, f.key, a)
        print(f"[{i}/{len(todo)}] {f.name[:28]:<28} {a['skill_score']:>5}/100  ({a['method']})")


def _ranked(args):
    conn = db.connect(args.db)
    fl = {f.key: f for f in db.load_freelancers(conn, args.query)}
    scores = score_all(list(fl.values()), db.load_analyses(conn), args.w_price, 1 - args.w_price)
    return fl, scores


def cmd_rank(args):
    fl, scores = _ranked(args)
    print(f"{'#':>3} {'Score':>6} {'Prix':>6} {'Comp.':>6}  {'Freelance':<28} {'Compétence':<24} {'Tarif':>7}  Note")
    for i, s in enumerate(scores[: args.top], 1):
        f = fl[s.key]
        print(f"{i:>3} {s.total:>6} {s.price if s.price is not None else '-':>6} {s.competence:>6}  "
              f"{f.name[:28]:<28} {(f.main_skill or f.query)[:24]:<24} {(f.price_min or 0):>6.0f}$  "
              f"{f.rating or '-'} ({f.review_count})")


def cmd_export(args):
    fl, scores = _ranked(args)
    with open(args.out, "w", newline="", encoding="utf-8-sig") as fh:  # utf-8-sig : accents OK dans Excel
        w = csv.writer(fh, delimiter=";")
        w.writerow(["rang", "score", "score_prix", "score_competences", "nom", "pseudo",
                    "competence_principale", "recherche", "prix_min", "prix_max", "devise", "note",
                    "nb_avis", "niveau", "pays", "delai_jours", "competences", "plateforme", "url"])
        for i, s in enumerate(scores, 1):
            f = fl[s.key]
            w.writerow([i, s.total, s.price, s.competence, f.name, f.username, f.main_skill, f.query,
                        f.price_min, f.price_max, f.currency, f.rating, f.review_count, f.level,
                        f.country, f.delivery_days, ", ".join(f.skills[:10]), f.source, f.gig_url])
    print(f"Exporté : {args.out} ({len(scores)} profils)")


# --------------------------------------------------------------------------- arguments


def main(argv=None):
    p = argparse.ArgumentParser(description="Collecte et classement de freelances")
    p.add_argument("--db", default="data/freelances.db")
    sub = p.add_subparsers(dest="cmd", required=True)

    def browser_args(sp, min_delay, max_delay):
        sp.add_argument("--source", default="fiverr", choices=SOURCES)
        sp.add_argument("--cdp", help="se brancher sur votre Chrome, ex. http://localhost:9222 (voir README)")
        sp.add_argument("--headless", action="store_true", help="navigateur invisible (sans --cdp)")
        sp.add_argument("--min-delay", type=float, default=min_delay, help="pause min entre deux pages (s)")
        sp.add_argument("--max-delay", type=float, default=max_delay, help="pause max entre deux pages (s)")

    b = sub.add_parser("bulk", help="collecte rapide multi-recherches (pages de recherche seulement)")
    b.add_argument("--file", default="recherches.txt", help="une ligne par recherche : mot-clé ; compétence")
    b.add_argument("--pages", type=int, default=3, help="pages par recherche (48 profils par page)")
    browser_args(b, 8, 15)
    b.set_defaults(func=cmd_bulk)

    s = sub.add_parser("scrape", help="collecte détaillée d'une recherche (pages de gig)")
    s.add_argument("query")
    s.add_argument("--skill", help="compétence principale à associer, ex. « Montage vidéo »")
    s.add_argument("--max", type=int, default=20, help="nombre de profils (défaut 20)")
    s.add_argument("--auto", action="store_true", help="sans surveillance : saute les gigs bloqués")
    s.add_argument("--cooldown", type=int, default=180, help="pause après un blocage en mode --auto (s)")
    browser_args(s, 25, 45)
    s.set_defaults(func=cmd_scrape)

    c = sub.add_parser("check", help="test court du scraping et des champs remplis")
    c.add_argument("query")
    c.add_argument("-n", type=int, default=5)
    browser_args(c, 25, 45)
    c.set_defaults(func=cmd_check)

    a = sub.add_parser("analyze", help="analyser les avis et compétences")
    a.add_argument("--query")
    a.add_argument("--method", default="auto", choices=["auto", "claude", "heuristique"])
    a.add_argument("--force", action="store_true", help="ré-analyser les profils déjà analysés")
    a.add_argument("--all", action="store_true", help="inclure les profils sans avis rédigés")
    a.set_defaults(func=cmd_analyze)

    for name, fn, helptext in (("rank", cmd_rank, "classement dans le terminal"),
                               ("export", cmd_export, "export CSV")):
        r = sub.add_parser(name, help=helptext)
        if name == "export":
            r.add_argument("out")
        r.add_argument("--query")
        r.add_argument("--w-price", type=float, default=0.4, help="poids du prix, de 0 à 1 (défaut 0.4)")
        r.add_argument("--top", type=int, default=30)
        r.set_defaults(func=fn)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
