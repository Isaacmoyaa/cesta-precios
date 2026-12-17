"""Tiendas online en la plataforma de Ocado: Bonpreu-Esclat y Alcampo.

Bonpreu-Esclat: compraonline.bonpreuesclat.cat. Alcampo: compraonline.alcampo.es (su robots.txt
permite el acceso a estas rutas).

1. Árbol de categorías: sale en additionalPageInfo.categories de la página raíz o de búsquedas.
2. Cada categoría final se recorre con /api/webproductpagews/v6/product-pages?categoryId=...
   paginando con nextPageToken.
Si la web responde con su desafío anti-robots, se respeta y no se sigue (ver browser.py).
DESACTIVADO por defecto mientras desde GitHub Actions responda con ese desafío.
"""
from __future__ import annotations

import logging
from urllib.parse import quote, urlencode

from .browser import JSONFetcher
from .common import Polite, Product, parse_size, to_float

log = logging.getLogger("cesta.ocado")
SITES = {
    "bonpreu": "https://www.compraonline.bonpreuesclat.cat",
    "alcampo": "https://www.compraonline.alcampo.es",
}
UNIT = {"PER_LITRE": "l", "PER_KG": "kg", "PER_KILOGRAM": "kg", "PER_UNIT": "ud", "EACH": "ud", "PER_ITEM": "ud"}
PAGE = 100
SEED_ES = ["leche", "pan", "aceite", "agua", "carne", "pescado", "fruta", "verdura", "queso", "yogur", "café", "galletas",
           "cerveza", "vino", "detergente", "papel", "champú", "gel", "congelados", "pasta", "arroz", "conservas", "embutido",
           "chocolate", "cereales", "zumo", "refresco", "limpieza", "higiene", "bebé", "mascotas", "huevos", "pizza", "snacks"]
SEED_QUERIES = ["llet", "pa", "oli", "aigua", "carn", "peix", "fruita", "verdura", "formatge", "iogurt", "cafè", "galetes",
                "cervesa", "vi", "detergent", "paper", "xampú", "gel", "congelats", "pasta", "arròs", "conserves", "embotit",
                "xocolata", "cereals", "sucs", "refrescos", "neteja", "higiene", "nadons", "mascotes", "ous", "pizza", "snacks"]


def _walk_categories(cats, leaves: dict):
    for c in cats or []:
        kids = c.get("childCategories") or []
        if kids:
            _walk_categories(kids, leaves)
        elif c.get("categoryId"):
            leaves[c["categoryId"]] = c.get("name")


def _promo(d: dict) -> tuple[str | None, float | None]:
    txt, prev = None, None
    for key in ("promotions", "promotion", "offers"):
        v = d.get(key)
        if isinstance(v, dict):
            v = [v]
        if isinstance(v, list) and v:
            p = v[0]
            txt = p.get("description") or p.get("promotionDescription") or p.get("name") or p.get("title")
            break
    for key in ("wasPrice", "previousPrice", "originalPrice"):
        w = d.get(key) or (d.get("price") or {}).get(key)
        if w:
            prev = to_float(w.get("amount") if isinstance(w, dict) else w)
            break
    return txt, prev


def normalize(d: dict, category: str | None, store: str = "bonpreu") -> Product | None:
    price = to_float((d.get("price") or {}).get("amount"))
    if not price or not d.get("retailerProductId"):
        return None
    up = d.get("unitPrice") or {}
    name = d.get("name") or ""
    size, unit = parse_size(d.get("packSizeDescription") or name)
    promo, prev = _promo(d)
    if prev and prev <= price:
        prev = None
    brand = (d.get("brand") or "").title() or None
    path = d.get("categoryPath") or []
    return Product(
        store=store, store_product_id=str(d["retailerProductId"]), name=name, price=price, brand=brand,
        category=path[0] if path else category, subcategory=" > ".join(path[1:]) or category,
        size=size, size_unit=unit, price_per_unit=to_float((up.get("price") or {}).get("amount")),
        reference_unit=UNIT.get(up.get("unitName") or ""), packaging=d.get("packSizeDescription"),
        previous_price=prev, promo=promo or ("Precio rebajado" if prev else None),
        image=(d.get("image") or {}).get("src"), url=f"{SITES[store]}/search?q={quote(name)}",
    )


def _decorated(data: dict):
    for g in data.get("productGroups") or []:
        yield from g.get("decoratedProducts") or []


def scrape(store: str = "bonpreu") -> list[Product]:
    base = SITES[store]
    api = base + "/api/webproductpagews/v6/product-pages"
    seeds = SEED_QUERIES if store == "bonpreu" else SEED_ES
    out: dict[str, Product] = {}
    polite = Polite(0.4, 1.0)
    with JSONFetcher(base + "/") as f:
        leaves: dict[str, str] = {}
        root = f.get(f"{api}?{urlencode({'maxPageSize': 1, 'maxProductsToDecorate': 0, 'tag': 'web'})}")
        if root:
            _walk_categories((root.get("additionalPageInfo") or {}).get("categories"), leaves)
        for q in seeds:  # completa el árbol con las categorías que salen en las búsquedas
            if f.blocked:
                break
            polite.wait()
            d = f.get(f"{api}/search?{urlencode({'q': q, 'maxPageSize': 1, 'maxProductsToDecorate': 0, 'tag': 'web'})}")
            if d:
                _walk_categories((d.get("additionalPageInfo") or {}).get("categories"), leaves)
        log.info("%s: %d categorías finales", store, len(leaves))

        for cid, cname in leaves.items():
            if f.blocked:
                break
            token, pages, before = None, 0, len(out)
            while pages < 40:
                params = {"categoryId": cid, "maxPageSize": PAGE, "maxProductsToDecorate": PAGE, "tag": "web"}
                if token:
                    params["pageToken"] = token
                polite.wait()
                data = f.get(f"{api}?{urlencode(params)}")
                if not data:
                    break
                n = 0
                for d in _decorated(data):
                    p = normalize(d, cname, store)
                    if p:
                        out[p.store_product_id] = p
                        n += 1
                pages += 1
                token = (data.get("metadata") or {}).get("nextPageToken")
                if not token or n == 0:
                    break
            log.info("%s: +%d (total %d)", cname, len(out) - before, len(out))
    return list(out.values())
