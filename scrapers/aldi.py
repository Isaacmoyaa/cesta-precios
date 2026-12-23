"""ALDI España: catálogo con precios (aldi.es/productos) y ofertas de la semana (aldi.es/ofertas.html).

Las páginas llegan ya montadas desde el servidor y su robots.txt permite leerlas. Cada ficha trae, en
este orden: [aviso "Oferta desde 26.12" o "19.12 - 22.12"], marca, nombre, [descuento "-18%" o
"2ª ud al -50%"], precio, [precio normal], formato ("1,5 l unidad") y precio por unidad ("l = 1.00").

Ojo con dos casos:
- "2ª ud al -50%": el número grande es lo que cuesta la 2ª unidad; el precio normal es el tachado.
- "Oferta desde 26.12": la rebaja aún no ha empezado; hasta ese día vale el precio normal.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .browser import JSONFetcher
from .common import Polite, Product, fix_size, parse_size, product_tiles, to_float

log = logging.getLogger("cesta.aldi")
BASE = "https://www.aldi.es"
PROD_RE = r"/producto/[^\"'?#]*?-(\d+)\.html"
CAT_RE = re.compile(r"^(?:https://www\.aldi\.es)?(/productos/[a-z0-9-]+(?:/[a-z0-9-]+)*\.html)$")
SKIP = {"marcas", "juguetes", "bazar"}          # repetidos por marca o que no son de súper
LAST = {"gourmet", "dulces-de-navidad"}          # temporales: solo aportan lo que no esté en su categoría
NOT_FOOD = re.compile(r"\b(hogar|menaje|cocina|bricolaje|moda|ropa|juguetes?|jard[ií]n|deportes?|oficina|electr[oó]nica|textil|decoraci[oó]n|bazar)\b", re.I)
PRICE = re.compile(r"^\d{1,3}[.,]\d{2}$")
BASEP = re.compile(r"(?:^|\s)(kg|l|litro|unidad|ud|100[ -]?g|100[ -]?ml|lavado|m|rollo)\s*=\s*(\d+[.,]\d+)", re.I)
REF = {"kg": ("kg", 1), "l": ("l", 1), "litro": ("l", 1), "unidad": ("ud", 1), "ud": ("ud", 1), "100g": ("kg", 10), "100ml": ("l", 10)}
MONTHS = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}


def _day(d: int, m: int, today: date) -> date:
    """Día y mes sin año: el más cercano a hoy (en diciembre, "3 de enero" es del año siguiente)."""
    return min((date(y, m, d) for y in (today.year - 1, today.year, today.year + 1)), key=lambda x: abs((x - today).days))


def flag_dates(text: str, today: date) -> tuple[date | None, date | None]:
    if m := re.match(r"(\d{1,2})\.(\d{1,2})\.?\s*[-–]\s*(\d{1,2})\.(\d{1,2})", text):
        return _day(int(m[1]), int(m[2]), today), _day(int(m[3]), int(m[4]), today)
    if m := re.search(r"desde(?: el)?\s*(\d{1,2})\.(\d{1,2})", text, re.I):
        return _day(int(m[1]), int(m[2]), today), None
    return None, None


def section_dates(text: str, today: date) -> tuple[date | None, date | None]:
    """'Del 19 al 22 de diciembre' / 'Del 28 de diciembre al 3 de enero' / 'Desde el 26 de diciembre de 2026'."""
    t = text.lower()
    if m := re.search(r"del?\s+(\d{1,2})(?:\s+de\s+([a-z]+))?\s+al\s+(\d{1,2})\s+de\s+([a-z]+)", t):
        m2 = MONTHS.get(m[4])
        m1 = MONTHS.get(m[2]) if m[2] else m2
        if m1 and m2:
            return _day(int(m[1]), m1, today), _day(int(m[3]), m2, today)
    if m := re.search(r"desde el (?:[a-zé]+ )?(\d{1,2}) de ([a-z]+)", t):
        if MONTHS.get(m[2]):
            return _day(int(m[1]), MONTHS[m[2]], today), None
    return None, None


def parse_tile(pid: str, url: str, node, cat: str | None, today: date) -> Product | None:
    h = node.find(["h2", "h3", "h4"])
    name = h.get_text(" ", strip=True) if h else None
    if not name:
        return None
    txt = [t for t in node.stripped_strings]
    i = next((k for k, t in enumerate(txt) if t == name), None)
    if i is None:
        return None
    before, after = txt[:i], txt[i + 1:]
    start = end = None
    brand = None
    for t in before:
        a, b = flag_dates(t, today)
        if a or b:
            start, end = a, b
        elif not re.search(r"\d", t) and len(t) < 40 and not re.match(r"(nuevo|novedad|oferta|agotado|vegano|bio)$", t, re.I):
            brand = t.replace("®", "").replace("™", "").strip().title() or None
    prices, badge, size_txt, ppu, ref, sugar = [], None, None, None, None, False
    after = after[:next((k for k, t in enumerate(after) if t == name), len(after))]
    # "kg = 5.17" puede llegar partido en trozos ("kg = ", "5.17"): lo que sigue al "=" es el precio por kilo, no un precio de antes
    eq = next((k for k, t in enumerate(after) if "=" in t), None)
    if eq is not None:
        if (m := BASEP.search(" ".join(after[max(0, eq - 1):eq + 2]))) and (r := REF.get(re.sub(r"[ -]", "", m[1].lower()))):
            ref, ppu = r[0], round(to_float(m[2]) * r[1], 2)
        after = after[:eq]
    for t in after:
        if t == "*":
            sugar = True
        elif PRICE.match(t.rstrip("*").strip()):
            prices.append(to_float(t.rstrip("*")))
            sugar |= t.endswith("*")
        elif re.search(r"%|\d\s*x\s*\d+\s*$|gratis", t, re.I) and not size_txt and len(t) < 40 and not prices:
            badge = t
        elif size_txt is None and prices:
            size_txt = t
    if not prices:
        return None
    shown, normal = prices[0], (prices[1] if len(prices) > 1 else None)
    price, prev, promo = shown, None, None
    second = bool(badge and re.search(r"2[ªa]\s*(ud|unidad)", badge, re.I))
    if second and normal:
        price, promo = normal, badge
    elif normal and normal > shown:
        prev = normal
    elif badge and not re.match(r"-\s*\d+\s*%$", badge):
        promo = badge
    if start and start > today or end and end < today:  # la oferta aún no vale (o ya ha pasado)
        price, prev, promo = normal or shown, None, None
        if not normal:
            return None
    size, unit = parse_size(size_txt or "")
    if price != shown or second:
        ppu = round(price / size, 2) if size and unit == ref else None
    img = node.find("img")
    src = (img.get("src") or img.get("data-src") or (img.get("srcset") or "").split(" ")[0]) if img else None
    return fix_size(Product(
        store="aldi", store_product_id=pid, name=name + (f" {brand}" if brand and brand.lower() not in name.lower() else ""),
        price=price, brand=brand, category=cat, size=size, size_unit=unit, price_per_unit=ppu, reference_unit=ref,
        packaging="impuesto azúcar en Cataluña aparte" if sugar else None, previous_price=prev, promo=promo,
        image=urljoin(BASE, src) if src and not src.startswith("data:") else None, url=urljoin(BASE, url)))


def parse_page(html: str, today: date | None = None) -> tuple[list[Product], list[str]]:
    """Fichas de una página de categoría y enlaces a otras categorías."""
    today = today or date.today()
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    cat = h1.get_text(" ", strip=True) if h1 else None
    prods = [p for pid, url, node in product_tiles(soup, PROD_RE) if (p := parse_tile(pid, url, node, cat, today))]
    links = sorted({m[1] for a in soup.find_all("a", href=True) if (m := CAT_RE.match(a["href"].split("?")[0].split("#")[0]))})
    return prods, links


def parse_offers(html: str, today: date | None = None) -> list[Product]:
    """Ofertas de alimentación en vigor hoy de la página de ofertas (las secciones de bazar se descartan)."""
    today = today or date.today()
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for pid, url, node in product_tiles(soup, PROD_RE):
        title = dates = None
        for prevh in node.find_all_previous(["h2", "h3", "h5"]):
            t = prevh.get_text(" ", strip=True)
            a, b = section_dates(t, today)
            if prevh.name == "h5" and dates is None and (a or b):
                dates = (a, b)
            elif dates and prevh.name in ("h2", "h3") and not a:
                title = t
                break
        if not dates or (dates[0] and dates[0] > today) or (dates[1] and dates[1] < today) or NOT_FOOD.search(title or ""):
            continue
        p = parse_tile(pid, url, node, title, today)
        if p and p.reference_unit in ("kg", "l"):
            if dates[1] and not p.promo and not p.previous_price:
                p.promo = f"Oferta de la semana, hasta el {dates[1].day}/{dates[1].month}"
            out.append(p)
    return out


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.7, 1.4)
    with JSONFetcher(BASE + "/") as f:
        _, links = parse_page(f.get_text(BASE + "/productos.html") or "")
        root = lambda u: u.split("/")[2].removesuffix(".html")  # noqa: E731
        todo = sorted((u for u in links if root(u) not in SKIP), key=lambda u: (root(u) in LAST, u))
        done = set(SKIP)
        log.info("Aldi: %d categorías de entrada", len(todo))
        while todo and not f.blocked and len(done) < 400:
            path = todo.pop(0)
            if path in done:
                continue
            done.add(path)
            polite.wait()
            prods, more = parse_page(f.get_text(BASE + path) or "")
            top = root(path)
            for p in prods:
                out.setdefault(p.store_product_id, p)
            new = [u for u in more if u not in done and u not in todo and root(u) == top]  # subcategorías de esta
            todo = new + todo
            log.info("%s: %d fichas (total %d)", path, len(prods), len(out))
        if not f.blocked:
            polite.wait()
            offers = parse_offers(f.get_text(BASE + "/ofertas.html") or "")
            extra = 0
            for p in offers:
                old = out.get(p.store_product_id)
                if not old:
                    extra += 1
                    out[p.store_product_id] = p
                elif p.previous_price or (p.promo and "semana" not in p.promo):
                    p.category = old.category
                    out[p.store_product_id] = p
            log.info("Aldi: %d ofertas de alimentación en vigor (%d no estaban en el catálogo)", len(offers), extra)
    return list(out.values())
