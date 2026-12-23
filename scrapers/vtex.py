"""Tiendas hechas con VTEX (La Sirena): catálogo público en JSON, el mismo que usa su propia web.

/api/catalog_system/pub/products/search?_from=0&_to=49 devuelve 50 productos por petición con nombre,
marca, código de barras (EAN), precio, precio anterior, promociones, categoría y foto.
"""
from __future__ import annotations

import json
import logging
import re

from .browser import JSONFetcher
from .common import Polite, Product, fix_size, parse_size, to_float

log = logging.getLogger("cesta.vtex")
SHOPS = {"lasirena": "https://www.lasirena.es"}
PAGE = 50
MAX = 2500  # tope de la propia API
UNIT = {"kilos": "kg", "kilo": "kg", "kg": "kg", "litros": "l", "litro": "l", "l": "l", "unidades": "ud", "unidad": "ud"}


def _names(items) -> list[str]:
    out = []
    for it in items or []:
        if isinstance(it, dict):
            n = it.get("name") or it.get("Name") or it.get("<Name>k__BackingField")
            if n:
                out.append(str(n))
    return out


def normalize(store: str, d: dict) -> Product | None:
    items = d.get("items") or []
    if not items:
        return None
    it = items[0]
    seller = next((s for s in it.get("sellers") or [] if s.get("sellerDefault")), (it.get("sellers") or [{}])[0])
    off = seller.get("commertialOffer") or {}
    price, lst = to_float(off.get("Price")), to_float(off.get("ListPrice"))
    if not price or off.get("IsAvailable") is False:
        return None
    name = (d.get("productName") or it.get("nameComplete") or "").strip()
    size, unit = parse_size(name)
    try:  # ficha técnica: cantidad neta con su unidad
        info = json.loads((d.get("Información complementaria") or ["{}"])[0])
        n, u = to_float(info.get("cantidadUnidadMedidaEtiq")), UNIT.get(str(info.get("desUnidadMedidaEtiq") or "").lower())
        if n and u:
            size, unit = n, u
        elif not size and to_float(info.get("netAmountGrams")):
            g = to_float(info["netAmountGrams"])
            size, unit = (g if g < 20 else g / 1000), "kg"
    except (TypeError, ValueError):
        pass
    granel = str(it.get("measurementUnit") or "").lower() == "kg"
    if granel:  # se vende al peso: "Price" es el precio por kilo
        size, unit = 1.0, "kg"
    cats = [c for c in (d.get("categories") or [""])[0].split("/") if c]
    promos = _names(off.get("PromotionTeasers")) + _names(off.get("Teasers")) + _names(off.get("DiscountHighLight"))
    promo = next((t for t in promos if re.search(r"\d\s*x\s*\d|%|2[ªa]", t)), None)
    img = ((it.get("images") or [{}])[0]).get("imageUrl")
    return fix_size(Product(
        store=store, store_product_id=str(d.get("productId")), name=name, price=price, brand=d.get("brand") or None,
        ean=it.get("ean") or None, category=cats[0] if cats else None, subcategory=cats[1] if len(cats) > 1 else None,
        size=size, size_unit=unit, price_per_unit=round(price / size, 2) if size else None, reference_unit=unit, packaging="granel" if granel else None,
        previous_price=lst if lst and lst > price else None, promo=promo,
        image=re.sub(r"(/arquivos/ids/\d+)(?=/)", r"\1-300-300", img) if img else None, url=d.get("link")))


def scrape(store: str) -> list[Product]:
    home = SHOPS[store]
    out: dict[str, Product] = {}
    polite = Polite(0.6, 1.2)
    with JSONFetcher(home + "/") as f:
        for start in range(0, MAX, PAGE):
            polite.wait()
            data = f.get(f"{home}/api/catalog_system/pub/products/search?_from={start}&_to={start + PAGE - 1}")
            if not data:
                break
            for d in data:
                p = normalize(store, d)
                if p:
                    out[p.store_product_id] = p
            log.info("%s: %d productos leídos (%d a la venta)", store, start + len(data), len(out))
            if len(data) < PAGE:
                break
    return list(out.values())
