"""Mercadona: usa la API JSON pública de tienda.mercadona.es (la misma que usa su web).

Recorre todas las categorías -> subcategorías -> productos. Opcionalmente pide la ficha de
cada producto nuevo para tener marca y EAN (se guarda en caché para no repetir peticiones).
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from .common import Polite, Product, session, to_float

log = logging.getLogger("cesta.mercadona")
BASE = "https://tienda.mercadona.es/api"
# Almacén que decide el surtido y precios por zona (bcn1, mad1, vlc1, svq1...).
WAREHOUSE = os.environ.get("MERCADONA_WH", "bcn1")
OWN_BRANDS = ("Hacendado", "Deliplus", "Bosque Verde", "Compy", "Solcare")


def guess_brand(name: str) -> str | None:
    for b in OWN_BRANDS:
        if re.search(rf"\b{re.escape(b)}\b", name, re.I):
            return b
    return None


def normalize(p: dict, cat_l0: str | None, cat_l1: str | None, detail: dict | None = None) -> Product:
    pi = p.get("price_instructions") or {}
    price = to_float(pi.get("unit_price"))
    prev = to_float(pi.get("previous_unit_price"))
    decreased = bool(pi.get("price_decreased"))
    size_unit = (pi.get("size_format") or "").lower() or None
    ref = (pi.get("reference_format") or "").lower() or None
    name = p.get("display_name") or ""
    detail = detail or {}
    return Product(
        store="mercadona",
        store_product_id=str(p["id"]),
        name=name,
        price=price,
        brand=detail.get("brand") or guess_brand(name),
        ean=detail.get("ean"),
        category=cat_l0,
        subcategory=cat_l1,
        size=to_float(pi.get("unit_size")),
        size_unit=size_unit,
        price_per_unit=to_float(pi.get("bulk_price")),
        reference_unit=ref,
        packaging=(p.get("packaging") or None),
        previous_price=prev if (decreased and prev and price and prev > price) else None,
        promo="Precio rebajado" if decreased else None,
        image=p.get("thumbnail"),
        url=p.get("share_url"),
    )


def scrape(details: bool = False, cache_path: Path | None = None) -> list[Product]:
    s, polite = session(), Polite(0.3, 0.8)
    params = {"lang": "es", "wh": WAREHOUSE}
    cache: dict = {}
    if cache_path and cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    tops = s.get(f"{BASE}/categories/", params=params, timeout=30).json()["results"]
    out: dict[str, Product] = {}
    for top in tops:
        for cat in top.get("categories", []):
            polite.wait()
            r = s.get(f"{BASE}/categories/{cat['id']}/", params=params, timeout=30)
            if r.status_code != 200:
                log.warning("Categoría %s: HTTP %s", cat["id"], r.status_code)
                continue
            data = r.json()
            for sub in data.get("categories", []):
                for p in sub.get("products", []):
                    pid = str(p["id"])
                    det = cache.get(pid)
                    if details and det is None:
                        polite.wait()
                        d = s.get(f"{BASE}/products/{pid}/", params=params, timeout=30)
                        det = {}
                        if d.status_code == 200:
                            j = d.json()
                            det = {"brand": j.get("brand"), "ean": j.get("ean")}
                        cache[pid] = det
                    out[pid] = normalize(p, top.get("name"), f"{cat.get('name')} > {sub.get('name')}", det)
            log.info("%s / %s: %d productos acumulados", top.get("name"), cat.get("name"), len(out))

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return list(out.values())
