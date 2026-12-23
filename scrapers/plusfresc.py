"""Plusfresc (tienda online compra.plusfresc.cat). No tiene robots.txt y sus precios se ven sin registrarse.

Las categorías salen al pasar el ratón por el menú (/products/<categoría>) y los productos los pinta
JavaScript al bajar por la página, así que se lee con un navegador normal (render.py). Los precios son
los de su zona por defecto (25001, Lleida). Cada ficha dice, por ejemplo:
    La 2ª unitat al 70% · Amb oferta surt a 0,62 € 0,96 € · Preu quilo : 2,48 € · 1ª = 0,96 €
    Oferta a preu reduït! · Amb oferta surt a 12,95 € 15,95 € · Preu litre : 17,26 €
    2,10 € · Preu litre : 2,80 €
"""
from __future__ import annotations

import logging
import re
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import Polite, Product, fix_size, parse_size, product_tiles, to_float
from .render import Renderer

log = logging.getLogger("cesta.plusfresc")
BASE = "https://compra.plusfresc.cat"
MENU = ("Frescos", "Alimentació", "Begudes", "Celler Plusfresc", "Congelats", "Lactis i Ous", "Cura Personal", "Neteja i Llar", "Nadons", "Mascotes")
CATEGORY = re.compile(r"^(?:https://compra\.plusfresc\.cat)?(/products/[\w-]+)$")
SKIP = {"/products/nadal", "/products/gourmet", "/products/novetats", "/products/vi-del-mes", "/products/per-a-la-llar"}  # repiten productos de otras
# por si el menú no se deja leer: al menos los lácteos
FALLBACK = ["/products/" + c for c in ("llet-fresca", "llet-sencera", "llet-semidesnatada", "llet-desnatada", "llet-sense-lactosa", "begudes-de-civada",
                                       "040201", "040202", "040203", "naturals", "gustos-i-fruites", "desnatats-i-0-", "bifidus", "flams", "natilles", "040601")]
TILE = r"/product-detail/(\w+)"
MONEY = re.compile(r"(\d+(?:\.\d{3})*,\d{2})\s*€")
LABEL = re.compile(r"([^€·|]{4,70}?)\s*[·|]?\s*Amb oferta surt a", re.I)   # cómo se llama la oferta: "Emporta't 4 i paga'n 3"
FIRST = re.compile(r"1[ªa]\s*=\s*(\d+,\d{2})\s*€")
PPU = re.compile(r"Preu\s+(\w+)\s*:\s*(\d+(?:[.,]\d+)?)\s*€", re.I)
UNIT = {"quilo": "kg", "kilo": "kg", "litre": "l", "unitat": "ud", "dosi": "ud", "dosis": "ud"}
SECOND = re.compile(r"(?:2[ªa]\s*(?:unitat|ut\.?|u\.?)|segona(?:\s+unitat)?)\D{0,8}(\d{1,3})\s*%", re.I)
READY = "document.querySelectorAll('a[href*=\"/product-detail/\"]').length > 0 && /\\d,\\d\\d\\s*€/.test(document.body.innerText)"
COUNT = "new Set([...document.querySelectorAll('a[href*=\"/product-detail/\"]')].map(a => a.getAttribute('href'))).size"


def categories(html: str) -> list[str]:
    out = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        m = CATEGORY.match(a["href"].split("?")[0])
        if m and m[1] not in out and m[1] not in SKIP:
            out.append(m[1])
    return out


def nice(name: str) -> str:
    """'Vi negre RAIMAT ABADIA, 75 cl' -> 'Vi negre Raimat Abadia, 75 cl'."""
    return re.sub(r"\b[A-ZÀ-ÜÇÑ][A-ZÀ-ÜÇÑ·'’]{2,}\b", lambda m: m[0].capitalize(), re.sub(r"\s+", " ", name)).strip()


def parse(html: str) -> tuple[list[Product], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    crumb = soup.find(attrs={"aria-label": "breadcrumb"})
    cats = [x.strip(" >") for x in crumb.get_text("|", strip=True).split("|") if x.strip(" >")] if crumb else []
    out = {}
    for pid, href, node in product_tiles(soup, TILE):
        head = node.find(["h4", "h5", "h6"])
        if not head:
            continue
        raw = head.get_text(" ", strip=True)
        link = head.find_parent("a")
        brand = link.get_text(" ", strip=True).replace(raw, "").strip() if link else ""
        text = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).replace(raw, " ")
        u = PPU.search(text)
        prices = [to_float(x.replace(".", "")) for x in MONEY.findall(PPU.sub(" ", text))]
        if not prices:
            continue
        shown, first = prices[0], FIRST.search(text)     # lo primero es el precio "con oferta"
        price = prev = promo = None
        s = SECOND.search(text)
        if first:                                        # oferta por varias unidades: 1ª = precio normal
            price = to_float(first[1])
            avg_off = round(2 * (1 - shown / price) * 100) if price else 0
            if s:
                d = int(s[1])
                promo = f"2ª unidad -{d if abs(d - avg_off) <= 6 else 5 * round(avg_off / 5)}%"
            else:
                n = re.search(r"\b(\d)\s*x\s*(\d)\b", text)
                label = LABEL.search(text)
                promo = f"{n[1]}x{n[2]}" if n else f"Oferta comprando varias: {str(shown).replace('.', ',')} € cada una" + (f" ({label[1].strip()})" if label else "")
        else:
            price = shown
            prev = next((x for x in prices[1:] if x > price), None)
        ref = UNIT.get(u[1].lower()) if u else None
        ppu = to_float(u[2]) if ref else None
        size, unit = parse_size(raw)
        if ppu and (not size or unit != ref):            # el €/kg que enseñan ya lleva la oferta puesta
            size, unit = round(shown / ppu, 3), ref
            if ref == "ud" and size >= 0.9:
                size = float(round(size))
        img = next((i for i in node.find_all("img") if i.get("src") or i.get("data-src")), None)
        src = (img.get("src") or img.get("data-src")) if img else ""
        out[pid] = fix_size(Product(
            store="plusfresc", store_product_id=pid, name=nice(raw), brand=nice(brand.upper()) or None, price=price, previous_price=prev, promo=promo,
            packaging="granel" if cats and cats[0] == "Frescos" and size == 1 and unit == "kg" and not parse_size(raw)[0] else None,
            category=cats[0] if cats else None, subcategory=cats[-1] if len(cats) > 1 else None, size=size, size_unit=unit,
            price_per_unit=round(price / size, 2) if size else None, reference_unit=unit,
            image=urljoin(BASE, src) if src and not src.startswith("data:") else None, url=urljoin(BASE, href)))
    return list(out.values()), cats[-1] if cats else None


def menu(r: Renderer) -> list[str]:
    """Pasa el ratón por cada sección del menú y apunta las categorías que aparecen."""
    found: list[str] = []
    try:
        r.page.wait_for_function("/Lactis i Ous/.test(document.body.innerText)", timeout=20000)
        time.sleep(2)
        no = r.page.get_by_text("Rebutjar", exact=True)   # solo las cookies imprescindibles
        if no.count() and no.first.is_visible():
            no.first.click(timeout=3000)
            time.sleep(1)
    except Exception as e:  # noqa: BLE001
        log.warning("menú: %s", str(e).splitlines()[0])
    for title in MENU:
        try:
            for loc in r.page.get_by_text(title, exact=True).all():
                if loc.is_visible():
                    loc.hover(timeout=4000)
                    time.sleep(0.8)
                    new = [c for c in categories(r.html()) if c not in found]
                    found += new
                    log.info("menú %s: %d categorías", title, len(new))
                    break
        except Exception as e:  # noqa: BLE001
            log.warning("menú %s: %s", title, str(e).splitlines()[0])
    return found


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.8, 1.6)
    with Renderer(BASE + "/", minutes=40) as r:
        if not r.open(BASE + "/"):
            return []
        todo = menu(r)
        log.info("Plusfresc: %d categorías", len(todo))
        for path in todo or FALLBACK:
            if r.blocked or r.out_of_time:
                break
            polite.wait()
            if not r.open(BASE + path, ready=READY):
                log.info("%s: sin productos", path)
                continue
            r.load_all(COUNT, pause=0.8)
            prods, cat = parse(r.html())
            new = [p for p in prods if p.store_product_id not in out]
            for p in new:
                out[p.store_product_id] = p
            log.info("%s (%s): %d productos, %d nuevos (total %d)", path, cat, len(prods), len(new), len(out))
    return list(out.values())
