"""Carrefour (con permiso de la cadena): API de listados de su supermercado online.

1. Categorías: mapa del sitio de alimentación (sitemap/food/categories), que su robots.txt publica.
2. Para cada categoría final: /cloud-api/plp-food-papi/v1/<ruta de la categoría>?offset=N
   devuelve 24 productos por página con precio, precio por unidad, precio tachado y promociones.
Respeta robots.txt y se detiene si la web bloquea (ver browser.py).
"""
from __future__ import annotations

import logging
import re

from .browser import JSONFetcher
from .common import Polite, Product, parse_size, to_float

log = logging.getLogger("cesta.carrefour")
BASE = "https://www.carrefour.es"
API = BASE + "/cloud-api/plp-food-papi/v1"
CAT_SITEMAP = BASE + "/sitemap/food/categories/categorySitemap-00000-of-00001.xml"
UNIT = {"kg": "kg", "l": "l", "litro": "l", "ud": "ud", "unidad": "ud", "docena": "docena"}
PAGE = 24
MAX_PAGES = 60


def leaf_categories(xml: str) -> list[str]:
    """Rutas de las categorías que no tienen subcategorías en el mapa del sitio (evita repetir productos)."""
    urls = sorted({u.replace(BASE, "") for u in re.findall(r"<loc>([^<]+/cat\d+/c)</loc>", xml)})
    prefixes = {u: u.rsplit("/", 2)[0] for u in urls}  # /supermercado/frescos/frutas/cat220006/c -> /supermercado/frescos/frutas
    return [u for u in urls if not any(o != u and o.startswith(prefixes[u] + "/") for o in urls)]


def normalize(it: dict, category: str | None) -> Product | None:
    price = to_float(it.get("price"))
    pid = it.get("product_id") or it.get("sku_id")
    if not price or not pid:
        return None
    strike = to_float(it.get("strikethrough_price"))
    promos = ((it.get("badge_map") or {}).get("promotions") or [])
    promo = promos[0].get("name") if promos else (it.get("badge") or {}).get("name")
    name = it.get("name") or ""
    size, unit = parse_size(name)
    brand = (it.get("brand") or "").title() or None
    return Product(
        store="carrefour", store_product_id=str(pid), name=name, price=price, brand=brand,
        category=category, size=size, size_unit=unit, price_per_unit=to_float(it.get("price_per_unit")),
        reference_unit=UNIT.get((it.get("measure_unit") or "").lower()),
        previous_price=strike if strike and strike > price else None, promo=promo,
        image=(it.get("images") or {}).get("desktop"), url=BASE + it["url"] if it.get("url") else None,
    )


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.8, 1.6)
    with JSONFetcher(BASE + "/") as f:
        cats = leaf_categories(f.get_text(CAT_SITEMAP) or "")  # get_text registra el código HTTP si falla o bloquea
        log.info("Carrefour: %d categorías finales", len(cats))
        for path in cats:
            if f.blocked:
                break
            before, offset = len(out), 0
            for _ in range(MAX_PAGES):
                polite.wait()
                data = f.get(f"{API}{path}" + (f"?offset={offset}" if offset else ""))
                if not data:
                    break
                res = data.get("results") or {}
                crumbs = ((data.get("breadcrumb") or {}).get("items") or [])
                cname = crumbs[0].get("text") if crumbs else None
                items = res.get("items") or []
                for it in items:
                    p = normalize(it, cname)
                    if p:
                        out[p.store_product_id] = p
                offset += PAGE
                if not items or offset >= (res.get("total_results") or 0):
                    break
            log.info("%s: +%d (total %d)", path, len(out) - before, len(out))
    return list(out.values())
