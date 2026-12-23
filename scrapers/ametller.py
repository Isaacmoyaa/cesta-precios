"""Ametller Origen: tienda online (www.ametllerorigen.com). Las páginas llegan montadas desde el servidor.

Cada categoría enseña 48 productos y un enlace "Mostrar más" a ?page=2, ?page=3... Cada ficha dice, por ejemplo:
    3,79 €/u. · 2x6,50€ (= 2 unidades por 6,50 €) o 2ªu - 30% · Unidad: 1700 g · 2,23€/Kg
    0,65 €/u. 0,89 €/u. · PRECIO CLUB (el primero, solo para socios) · Unidad: 330 ml · 1,97€/L 2,70€/L
    0,81 €/u. · *Peso unidad aprox.: 290 g · 2,79€/Kg (se pesa)
Los textos pueden llegar partidos ("3,79", "€/", "u."), así que los precios se buscan en el texto seguido de la ficha
y se comprueban: precio = precio por kilo x formato.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .browser import JSONFetcher
from .common import Polite, Product, fix_size, parse_size, product_tiles, to_float

log = logging.getLogger("cesta.ametller")
BASE = "https://www.ametllerorigen.com"
CATS = ["fruta", "verdura", "carne-y-charcuteria", "pescado", "lacteos-y-huevos", "platos-cocinados", "horno", "despensa",
        "bebidas", "bodega-y-cervezas", "veggie-productos", "mascotas", "hogar", "navidad", "essencials", "gourmet",
        "sin-gluten", "promociones"]
PROD_RE = r"/es/[^/?#]+/(\d+)\.html"
PRICE = re.compile(r"(\d+(?:[.,]\d{1,2})?)\s*€\s*/\s*(100\s*g|100\s*ml|[a-zñ]+)", re.I)
BASE_UNITS = {"kg": ("kg", 1), "l": ("l", 1), "100g": ("kg", 10), "100ml": ("l", 10), "docena": ("ud", 1 / 12)}  # -> unidad y factor
PLAIN = re.compile(r"^(\d+(?:[.,]\d{1,2})?)\s*€$")
PROMO = re.compile(r"^\d+\s*x\s*\d+(?:[.,]\d+)?\s*€?$|2\s*[ªa]\s*u|%|promo", re.I)
FORMAT = re.compile(r"(?:unidad|pack|peso|envase|bandeja|caja|manojo)[^:\d]*:\s*(\d+(?:[.,]\d+)?\s*(?:kg|g|ml|cl|l))\b", re.I)
WEIGHED = re.compile(r"peso\s+unidad\s+aprox", re.I)                    # se pesa: el precio de la unidad es aproximado
PACKED = re.compile(r"\b(bolsa|bandeja|malla|caja|pack|bote|tarrina|manojo|cesta|\d+\s*uds?)\b", re.I)
CLUB = re.compile(r"pre(?:cio|u)\s+club", re.I)
MAX_PAGES = 25


def parse_tile(pid: str, url: str, node, cat: str | None) -> Product | None:
    txt = list(node.stripped_strings)
    img = node.find("img")
    name = (img.get("alt") or "").strip() if img else ""
    if not name:
        name = next((t for t in txt if len(t) > 8 and "€" not in t and "wishlist" not in t.lower()), "")
    whole = re.sub(r"\s+", " ", " ".join(txt)).replace(name, " ") if name else ""
    units, bases = [], []                                               # rebajado: "0,65 €/u. 0,89 €/u." y "1,97€/L 2,70€/L"
    for m in PRICE.finditer(whole):
        if b := BASE_UNITS.get(re.sub(r"\s", "", m[2].lower())):
            bases.append((to_float(m[1]) * b[1], b[0]))
        else:
            units.append(to_float(m[1]))
    price = units[0] if units else None
    base, ref = bases[0] if bases else (None, None)
    prev = next((x for x in units[1:] if price and x > price), None) or max((to_float(m[1]) for t in txt if (m := PLAIN.match(t))), default=None)
    promo = next((re.sub(r"\s+", " ", t) for t in txt if t != name and len(t) < 30 and PROMO.search(t)), None)
    if CLUB.search(whole) and (prev or len(bases) > 1):                 # solo para socios: contamos lo que paga todo el mundo
        promo = f"{price:.2f} € con tarjeta Club".replace(".", ",") if price else "Rebajado con tarjeta Club"
        price, prev = prev or None, None
        base = bases[1][0] if len(bases) > 1 else base
    size, unit = parse_size(m[1]) if (m := FORMAT.search(whole)) else parse_size(name)
    loose = False
    if WEIGHED.search(whole) and base and ref == "kg" and not PACKED.search(name) and not parse_size(name)[0]:
        price, prev, size, unit, loose = base, None, 1.0, "kg", True    # fruta, carne o pescado sueltos: a precio por kilo
    elif base and size and unit == ref:                                 # se cuadra con el precio por kilo; si no coincide, manda la cuenta
        calc = round(base * size, 2)
        if price is None or abs(price - calc) > max(0.03, 0.12 * calc):
            price = calc
    elif base and not price and not size and ref == "kg":
        price, size, unit, loose = base, 1.0, "kg", True
    if not name or not price or loose and price > 300:                  # el azafrán a precio por kilo no dice cuánto cuesta el bote
        return None
    brand = "Ametller Origen" if "ametller origen" in name.lower() else None
    src = (img.get("src") or "") if img else ""
    return fix_size(Product(
        store="ametller", store_product_id=pid, name=name, price=round(price, 2), brand=brand, category=cat, size=size, size_unit=unit,
        packaging="granel" if loose else None, price_per_unit=round(base, 2) if base else None, reference_unit=ref,
        previous_price=prev if prev and prev > price else None, promo=promo,
        image=urljoin(BASE, src) if src and not src.startswith("data:") else None, url=urljoin(BASE, url)))


def parse_page(html: str) -> tuple[list[Product], bool]:
    """Fichas de una página y si hay más ("Mostrar más")."""
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    cat = h1.get_text(" ", strip=True).capitalize() if h1 else None
    prods = [p for pid, url, node in product_tiles(soup, PROD_RE) if (p := parse_tile(pid, url, node, cat))]
    more = any(re.search(r"mostrar m[aá]s|veure m[eé]s", a.get_text(" ", strip=True), re.I) for a in soup.find_all(["a", "button"]))
    return prods, more


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.8, 1.6)
    with JSONFetcher(BASE + "/") as f:
        for cat in CATS:
            if f.blocked:
                break
            before = len(out)
            for page in range(1, MAX_PAGES + 1):
                polite.wait()
                prods, more = parse_page(f.get_text(f"{BASE}/es/{cat}" + (f"?page={page}" if page > 1 else "")) or "")
                new = [p for p in prods if p.store_product_id not in out]
                for p in new:
                    out[p.store_product_id] = p
                if not new and page > 1 or not prods or not more:
                    break
            log.info("%s: +%d en %d páginas (total %d)", cat, len(out) - before, page, len(out))
    return list(out.values())
