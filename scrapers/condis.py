"""Condis: compraonline.condis.es (su robots.txt permite todo salvo /private/).

1. Categorías: del sitemap.xml (URLs del tipo /<nombre>/c/<código>/es_ES).
2. Cada página de categoría se lee de tres maneras, de más a menos fiable, y se registra cuál funciona:
   a) JSON embebido (__NEXT_DATA__ u otros <script type="application/json">),
   b) JSON-LD de productos,
   c) tarjetas de producto del HTML: nombre (h2), "1,94 €7,76€/Kilo", "Antes 1,95 €", "Segunda Unidad 50%".
La primera ejecución en GitHub dirá qué vía sirve; el registro deja el diagnóstico para ajustarlo.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .browser import JSONFetcher
from .common import Polite, Product, parse_size, to_float

log = logging.getLogger("cesta.condis")
BASE = "https://compraonline.condis.es"
CAT_RE = re.compile(r"^https://compraonline\.condis\.es/[^<>\s]+/c/[^/<>\s]+/es_ES$")
PRICE_RE = re.compile(r"(\d+,\d{2})\s*€\s*(\d+,\d{2})\s*€\s*/\s*(Kilo|Litro|Unidad|Docena)", re.I)
BEFORE_RE = re.compile(r"Antes\s*(\d+,\d{2})\s*€", re.I)
PROMO_RE = re.compile(r"(Segunda Unidad\s*\d+\s*%|2ªu\s*\d+\s*%[^A-Z]*?(?=\s|$)|\d+\s*[xX]\s*\d+|Dto\s*[\d.,]+\s*€[^A-Z]*?unidad|3ª\s*unidad[^A-Z]*?%)")
UNIT = {"kilo": "kg", "litro": "l", "unidad": "ud", "docena": "docena"}
MAX_PAGES = 30


def category_urls(f: JSONFetcher) -> list[str]:
    xml = f.get_text(BASE + "/sitemap.xml") or ""
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
    subs = [u for u in locs if u.endswith(".xml")]
    for u in subs[:30]:  # índice de sitemaps: abrimos los hijos
        locs += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", f.get_text(u) or "")
    cats = sorted({u for u in locs if CAT_RE.match(u)})
    log.info("Condis: %d sitemaps, %d categorías", len(subs), len(cats))
    return cats


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def _product(pid, name, price, ppu=None, ref=None, prev=None, promo=None, img=None, url=None, brand=None, cat=None):
    if not (pid and name and price):
        return None
    size, unit = parse_size(name)
    nice = name[:1].upper() + name[1:].lower() if (name.isupper() or name.islower()) else name
    return Product(store="condis", store_product_id=str(pid), name=nice, price=price, brand=brand, category=cat,
                   size=size, size_unit=unit, price_per_unit=ppu, reference_unit=ref,
                   previous_price=prev if prev and prev > price else None, promo=promo, image=img, url=url)


def from_json(soup, cat) -> list[Product]:
    out = []
    for sc in soup.find_all("script", type=re.compile("json")):
        try:
            data = json.loads(sc.string or "")
        except (TypeError, ValueError):
            continue
        for d in _walk(data):
            if d.get("@type") == "Product":  # JSON-LD
                off = d.get("offers") or {}
                off = off[0] if isinstance(off, list) and off else off
                p = _product(d.get("sku") or d.get("productID") or d.get("url"), d.get("name"),
                             to_float(off.get("price")) if isinstance(off, dict) else None,
                             img=d.get("image") if isinstance(d.get("image"), str) else None, url=d.get("url"), cat=cat)
            else:
                pr = d.get("price")
                price = to_float(pr.get("value") or pr.get("formattedValue")) if isinstance(pr, dict) else None
                p = _product(d.get("code") or d.get("id"), d.get("name"), price, cat=cat,
                             url=urljoin(BASE, d["url"]) if isinstance(d.get("url"), str) else None) if price else None
            if p:
                out.append(p)
    return out


def from_cards(soup, cat) -> list[Product]:
    out, seen = [], set()
    for h in soup.find_all(["h2", "h3"]):
        name = h.get_text(" ", strip=True)
        card = h
        for _ in range(4):  # subimos hasta el contenedor que tenga el precio
            card = card.parent
            if card is None:
                break
            text = card.get_text(" ", strip=True)
            m = PRICE_RE.search(text)
            if m:
                break
        else:
            continue
        if not card or not m or name in seen:
            continue
        seen.add(name)
        a = card.find("a", href=True)
        img = card.find("img")
        b = BEFORE_RE.search(text)
        pm = PROMO_RE.search(text)
        pid = re.search(r"/p/([^/]+)", a["href"]).group(1) if a and "/p/" in a["href"] else name
        p = _product(pid, name, to_float(m.group(1)), to_float(m.group(2)), UNIT.get(m.group(3).lower()),
                     to_float(b.group(1)) if b else None, pm.group(1).strip(" ,") if pm else ("Oferta" if b else None),
                     img.get("src") if img else None, urljoin(BASE, a["href"]) if a else None, cat=cat)
        if p:
            out.append(p)
    return out


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.8, 1.6)
    stats = {"json": 0, "tarjetas": 0, "vacías": 0}
    with JSONFetcher(BASE + "/") as f:
        for url in category_urls(f):
            if f.blocked:
                break
            before, page = len(out), 0
            while page < MAX_PAGES:
                polite.wait()
                html = f.get_text(url + (f"?page={page}" if page else ""))
                if not html:
                    break
                soup = BeautifulSoup(html, "html.parser")
                h1 = soup.find("h1")
                cat = h1.get_text(strip=True) if h1 else None
                found = from_json(soup, cat)
                via = "json"
                if not found:
                    found, via = from_cards(soup, cat), "tarjetas"
                stats[via if found else "vacías"] += 1
                new = [p for p in found if p.store_product_id not in out]
                for p in found:
                    out[p.store_product_id] = p
                if not new:  # sin productos nuevos: no hay más páginas (o la paginación no es por ?page=)
                    break
                page += 1
            log.info("%s: +%d (total %d)", url.replace(BASE, ""), len(out) - before, len(out))
    log.info("Condis: %d productos. Páginas por vía: %s", len(out), stats)
    return list(out.values())
