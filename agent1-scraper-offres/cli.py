"""Agent 1 : collecte d'offres de missions freelance.

  python cli.py collect                         toutes les recherches de recherches.txt -> data/offres.csv
  python cli.py collect "logo design" -n 30     une seule recherche
  python cli.py sources                         plateformes disponibles

Le CSV produit se charge tel quel dans le dashboard de matching (agent3-dashboard-matching/app.py).
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter

from agent.models import COLONNES
from agent.sources import SOURCES
from agent.sources.freelancer import ApiError


def read_searches(path: str) -> list[str]:
    """recherches.txt : un mot-clé par ligne, # pour commenter."""
    out = []
    for line in open(path, encoding="utf-8-sig"):
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def write_csv(path: str, offres) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    # Séparateur « , » : le matching devine le séparateur en comptant « ; » et « , » sur le début
    # du fichier, et les descriptions contiennent beaucoup de virgules. BOM pour Excel.
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLONNES, delimiter=",")
        w.writeheader()
        for o in offres:
            w.writerow(o.ligne())


def cmd_collect(args):
    recherches = [args.query] if args.query else read_searches(args.file)
    offres: dict[str, object] = {}
    for nom in args.source:
        source = SOURCES[nom](min_delay=args.min_delay, max_delay=args.max_delay,
                              heures_defaut=args.heures_defaut)
        try:
            for kw in recherches:
                n = nouveaux = 0
                try:
                    for o in source.search(kw, max_results=args.n):
                        n += 1
                        if o.id not in offres:      # une offre trouvée par 2 recherches n'est gardée qu'une fois
                            offres[o.id] = o
                            nouveaux += 1
                except ApiError as e:
                    print(f"  {nom} : arrêt ({e})")
                    break
                print(f"{nom:<11} {kw:<30} {n:>4} offres, {nouveaux:>4} nouvelles")
        finally:
            source.close()

    write_csv(args.out, offres.values())
    print(f"\n{len(offres)} offres écrites dans {args.out}")
    domaines = Counter(o.domaine or "(à deviner par le matching)" for o in offres.values())
    for d, c in domaines.most_common():
        print(f"  {c:>4}  {d}")


def cmd_sources(_args):
    for nom in SOURCES:
        print(nom)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect", help="collecter des offres")
    c.add_argument("query", nargs="?", help="un mot-clé ; sinon toutes les lignes de --file")
    c.add_argument("--file", default="recherches.txt")
    c.add_argument("--source", nargs="+", default=list(SOURCES), choices=list(SOURCES))
    c.add_argument("-n", type=int, default=50, help="offres max par recherche (défaut 50)")
    c.add_argument("--out", default="data/offres.csv")
    c.add_argument("--heures-defaut", type=float, default=20,
                   help="heures estimées d'une offre à l'heure quand la plateforme ne dit rien")
    c.add_argument("--min-delay", type=float, default=1.5)
    c.add_argument("--max-delay", type=float, default=3.0)
    c.set_defaults(func=cmd_collect)

    s = sub.add_parser("sources", help="plateformes disponibles")
    s.set_defaults(func=cmd_sources)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
