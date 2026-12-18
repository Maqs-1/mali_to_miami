"""Outils pour fouiller les JSON embarqués dans les pages, sans dépendre de leur structure exacte.

Les sites changent souvent leurs classes CSS ; les données JSON embarquées bougent moins,
mais leurs chemins changent aussi. On cherche donc par forme (clés présentes) plutôt que par chemin.
"""
from __future__ import annotations

import json
from typing import Any, Iterator

from bs4 import BeautifulSoup


def embedded_json(soup: BeautifulSoup) -> list[Any]:
    blobs = []
    for tag in soup.find_all("script"):
        t = (tag.get("type") or "").lower()
        if t in ("application/json", "application/ld+json"):
            try:
                blobs.append(json.loads(tag.string or tag.get_text() or ""))
            except (json.JSONDecodeError, TypeError):
                continue
    return blobs


def walk(obj: Any, parent_key: str | None = None) -> Iterator[tuple[str | None, Any]]:
    """Parcourt récursivement et rend (clé parente, valeur) pour chaque dict/list rencontré."""
    stack = [(parent_key, obj)]
    while stack:
        key, cur = stack.pop()
        yield key, cur
        if isinstance(cur, dict):
            stack.extend(reversed(list(cur.items())))  # ordre du document conservé
        elif isinstance(cur, list):
            stack.extend((key, v) for v in reversed(cur))


def dicts_with(obj: Any, *required: str) -> Iterator[tuple[str | None, dict]]:
    for key, v in walk(obj):
        if isinstance(v, dict) and all(r in v for r in required):
            yield key, v


def first(d: dict, *paths: str, default=None):
    """first(d, "a", "b.c") : renvoie la première valeur non vide trouvée."""
    for p in paths:
        cur: Any = d
        for part in p.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                cur = None
                break
        if cur not in (None, "", [], {}):
            return cur
    return default


def to_float(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace("\u202f", "").replace(",", ".")
    num = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    try:
        return float(num) if num else None
    except ValueError:
        return None


def strings(v) -> list[str]:
    """Normalise une liste de compétences/langues : ["a", {"name": "b"}] -> ["a", "b"]."""
    out = []
    for item in v if isinstance(v, list) else [v]:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            s = first(item, "name", "title", "text", "label", "value")
            if isinstance(s, str):
                out.append(s)
    seen, uniq = set(), []
    for s in (x.strip() for x in out):
        if s and s.lower() not in seen:
            seen.add(s.lower())
            uniq.append(s)
    return uniq
