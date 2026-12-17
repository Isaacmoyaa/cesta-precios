"""Dia: API de búsqueda de dia.es (/api/v1/search-back/search).

No hay listado por categorías accesible, así que se lanza una lista amplia de búsquedas
(scrapers/queries.py), se recorren todas sus páginas (30 productos por página) y se
deduplica por id.

DESACTIVADO por defecto: la API de Dia está protegida contra robots (Akamai) y no vamos a
saltarnos esa protección. Solo se debe activar con permiso de Dia o si dejan de bloquear
el acceso. Ver README.

Precios Club Dia: si el precio solo es para socios, se guarda el precio normal y el de socio
como texto de oferta, para no mostrar a todo el mundo un precio que no tendrá.
"""
from __future__ import annotations

import logging
import os
import re
from urllib.parse import quote

from .browser import JSONFetcher
from .common import Polite, Product, parse_size, to_float
from .queries import queries

log = logging.getLogger("cesta.dia")
BASE = "https://www.dia.es"
UNIT = {"LITRO": "l", "KILO": "kg", "KG": "kg", "UNIDAD": "ud", "DOCENA": "docena", "METRO": "m"}
MULTI = re.compile(r"\d\s*X\s*\d|2\s*[ªA]\s*(UD|UNIDAD)|\d+\s*%", re.I)
MAX_PAGES = int(os.environ.get("DIA_MAX_PAGES", "15"))


def normalize(it: dict) -> Product | None:
    pr = it.get("prices") or {}
    price = to_float(pr.get("price"))
    if not price:
        return None
    strike = to_float(pr.get("strikethrough_price"))
    ppu = to_float(pr.get("price_per_unit"))
    promos = it.get("promotions") or []
    club = bool(pr.get("is_club_price")) or any(p.get("only_club_dia") for p in promos)
    promo_txt, prev = None, None
    if club and strike and strike > price:
        promo_txt = f"Club Dia: {price:.2f} €".replace(".", ",")
        if ppu:
            ppu = round(ppu * strike / price, 2)
        price = strike
    elif pr.get("is_promo_price") and strike and strike > price:
        prev = strike
        promo_txt = "Precio rebajado"
    general = [p for p in promos if not p.get("only_club_dia")]
    if general:
        # textos tipo "3X2" o "2ª UD AL 50%" los entiende la web: se guardan tal cual
        desc = general[0].get("description") or ""
        promo_txt = desc if MULTI.search(desc) else (general[0].get("short_description") or desc or promo_txt)
    name = it.get("display_name") or ""
    size, unit = parse_size(name)
    sku = str(it.get("sku_id") or it.get("object_id"))
    return Product(
        store="dia", store_product_id=sku, name=name, price=price,
        brand=it.get("brand"), category=it.get("l1_category_description"),
        subcategory=it.get("l2_category_description"), size=size, size_unit=unit,
        price_per_unit=ppu, reference_unit=UNIT.get((pr.get("measure_unit") or "").upper()),
        previous_price=prev, promo=promo_txt,
        image=BASE + it["image"] if it.get("image") else None,
        url=BASE + it["url"] if it.get("url") else None,
    )


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.3, 0.8)
    with JSONFetcher(BASE + "/") as f:
        for q in queries():
            if f.blocked:
                break
            before, page = len(out), 1
            while page <= MAX_PAGES:
                polite.wait()
                data = f.get(f"{BASE}/api/v1/search-back/search?q={quote(q)}&page={page}")
                if not data:
                    break
                for it in data.get("search_items") or []:
                    p = normalize(it)
                    if p:
                        out[p.store_product_id] = p
                total = (data.get("pagination") or {}).get("total_pages") or 1
                if page >= total:
                    break
                page += 1
            log.info("'%s': +%d (total %d)", q, len(out) - before, len(out))
    return list(out.values())
