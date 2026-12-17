"""Dia (beta): lee las páginas de categoría de dia.es, que vienen renderizadas en el servidor.

Estrategia, de más a menos fiable:
  1. JSON embebido en la página (Next.js __NEXT_DATA__ u otros <script type="application/json">).
  2. JSON-LD de productos (schema.org).
  3. Tarjetas de producto en el HTML: enlace /p/<id>, precio "4,29 €" y "(7,94 €/KILO)".
La primera ejecución en GitHub Actions dirá cuál funciona; el scraper registra cuántos productos
saca por cada vía para poder ajustarlo.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import Polite, Product, parse_size, session, to_float

log = logging.getLogger("cesta.dia")
BASE = "https://www.dia.es"
CAT_RE = re.compile(r"^/[a-z0-9\-]+(?:/[a-z0-9\-]+)?/c/L\d+$")
PROD_RE = re.compile(r"/p/(\d+)$")
PRICE_RE = re.compile(r"(\d+,\d{2})\s*€")
PPU_RE = re.compile(r"\((\d+,\d{2})\s*€\s*/\s*([A-ZÁÉÍÓÚa-z]+)\)")
UNIT_MAP = {"KILO": "kg", "KG": "kg", "LITRO": "l", "LT": "l", "L": "l", "UNIDAD": "ud", "UD": "ud", "DOCENA": "docena"}
DIA_BRANDS = ("Selección de Dia", "Dia Al Punto", "Dia Lactea", "Dia Láctea", "Dia")


def guess_brand(name: str) -> str | None:
    for b in DIA_BRANDS:
        if re.search(rf"\b{re.escape(b)}\b", name):
            return "Dia" if b.startswith("Dia") or b.startswith("Selección") else b
    return None


def category_urls(s) -> list[str]:
    """Categorías de segundo nivel (L2xxx) a partir del sitemap o, si falla, de la portada."""
    urls: set[str] = set()
    try:
        r = s.get(f"{BASE}/sitemap.xml", timeout=30)
        if r.ok:
            for loc in re.findall(r"<loc>([^<]+)</loc>", r.text):
                if "/c/L2" in loc:
                    urls.add(loc.strip())
    except Exception as e:  # noqa: BLE001
        log.warning("Sitemap no disponible: %s", e)
    if not urls:
        r = s.get(BASE, timeout=30)
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.select("a[href]"):
            h = a["href"].split("?")[0]
            if CAT_RE.match(h):
                urls.add(urljoin(BASE, h))
    log.info("Dia: %d categorías", len(urls))
    return sorted(urls)


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def from_embedded_json(soup, category) -> list[Product]:
    out = []
    for sc in soup.find_all("script", type=re.compile("json")):
        try:
            data = json.loads(sc.string or "")
        except (ValueError, TypeError):
            continue
        for d in _walk(data):
            name = d.get("display_name") or d.get("name")
            sku = d.get("sku_id") or d.get("object_id") or d.get("sku")
            prices = d.get("prices") or {}
            price = to_float(prices.get("price")) if isinstance(prices, dict) else to_float(d.get("price"))
            if not (name and sku and price):
                continue
            size, unit = parse_size(name)
            out.append(Product(
                store="dia", store_product_id=str(sku), name=name, price=price,
                brand=d.get("brand") or guess_brand(name), category=category,
                size=size, size_unit=unit,
                price_per_unit=to_float(prices.get("price_per_unit")) if isinstance(prices, dict) else None,
                reference_unit=(prices.get("measure_unit") or "").lower() or None if isinstance(prices, dict) else None,
                previous_price=to_float(prices.get("strikethrough_price")) if isinstance(prices, dict) else None,
                image=urljoin(BASE, d["image"]) if isinstance(d.get("image"), str) else None,
                url=urljoin(BASE, d["url"]) if isinstance(d.get("url"), str) else None,
            ))
    return out


def from_cards(soup, category) -> list[Product]:
    out, seen = [], set()
    for a in soup.select("a[href*='/p/']"):
        m = PROD_RE.search(a["href"].split("?")[0])
        if not m or m.group(1) in seen:
            continue
        card = a.find_parent("li") or a.find_parent("article") or a.parent
        text = card.get_text(" ", strip=True) if card else ""
        pm = PRICE_RE.findall(PPU_RE.sub(" ", text))  # sin el precio por kilo/litro
        if not pm:
            continue
        seen.add(m.group(1))
        name = (a.get("title") or a.get_text(" ", strip=True) or (a.find("img") or {}).get("alt") or "").strip()
        ppu = PPU_RE.search(text)
        size, unit = parse_size(name)
        img = card.find("img") if card else None
        price = to_float(pm[-1])  # si hay precio tachado + actual, el actual suele ir después
        prev = to_float(pm[0]) if len(pm) > 1 and to_float(pm[0]) > price else None
        out.append(Product(
            store="dia", store_product_id=m.group(1), name=name, price=price,
            brand=guess_brand(name), category=category, size=size, size_unit=unit,
            price_per_unit=to_float(ppu.group(1)) if ppu else None,
            reference_unit=UNIT_MAP.get(ppu.group(2).upper()) if ppu else None,
            previous_price=prev, promo="Precio rebajado" if prev else None,
            image=urljoin(BASE, img["src"]) if img and img.get("src") else None,
            url=urljoin(BASE, a["href"]),
        ))
    return out


def scrape() -> list[Product]:
    s, polite = session(), Polite(0.6, 1.4)
    out: dict[str, Product] = {}
    stats = {"json": 0, "cards": 0}
    for url in category_urls(s):
        polite.wait()
        r = s.get(url, timeout=30)
        if r.status_code != 200:
            log.warning("%s: HTTP %s", url, r.status_code)
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        h1 = soup.find("h1")
        category = h1.get_text(strip=True) if h1 else url.rsplit("/c/", 1)[0].rsplit("/", 1)[-1]
        found = from_embedded_json(soup, category)
        stats["json"] += len(found)
        if not found:
            found = from_cards(soup, category)
            stats["cards"] += len(found)
        for p in found:
            out[p.store_product_id] = p
    log.info("Dia: %d productos (vía JSON %d, vía tarjetas %d)", len(out), stats["json"], stats["cards"])
    return list(out.values())
