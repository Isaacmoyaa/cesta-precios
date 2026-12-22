"""Condis: compraonline.condis.es (su robots.txt permite todo salvo /private/).

1. Categorías: del sitemap.xml (URLs del tipo /<nombre>/c/<código>/es_ES).
2. Cada categoría enseña 24 productos y carga el resto al bajar por la página, así que se abre con un
   navegador normal (render.py) y se baja hasta el final. Si el navegador no está disponible, se leen
   al menos los 24 primeros con una petición simple.
3. De cada tarjeta: nombre, "1,94 €7,76€/Kilo", "Antes 1,95 €" y la promoción ("Segunda Unidad 50%",
   "2ªu 70%,prod.-valor", "3x2", "Dto 2.20€ en la unidad"). La marca y el código de barras, si vienen
   en los datos JSON que pide su propia página.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from .browser import JSONFetcher
from .common import Polite, Product, fix_size, parse_size, to_float

log = logging.getLogger("cesta.condis")
BASE = "https://compraonline.condis.es"
CAT_RE = re.compile(r"^https://compraonline\.condis\.es/[^<>\s]+/c/[^/<>\s]+/es_ES$")
PRICE_RE = re.compile(r"(\d+,\d{2})\s*€\s*(\d+,\d{2})\s*€\s*/\s*([A-Za-zÀ-ÿ]+)")   # "1,94 €7,76€/Kilo", "3,48 €6,96€/Kg"
ONLY_PRICE_RE = re.compile(r"(\d+,\d{2})\s*€")
BEFORE_RE = re.compile(r"Antes\s*(\d+,\d{2})\s*€", re.I)
DTO_RE = re.compile(r"Dto\.?\s*(\d+(?:[.,]\d+)?)\s*€\s*en la unidad", re.I)
UNIT = {"kilo": "kg", "kg": "kg", "litro": "l", "l": "l", "unidad": "ud", "ud": "ud", "u": "ud", "docena": "docena"}
NOISE = re.compile(r"^(promoci[oó]n|oferta|antes|novedad|nuevo|a[ñn]adir( al carrito)?|agotado|[\d.,]+\s*€.*|€.*|[\d.,]+|kilo|litro|unidad|/.*)$", re.I)
COUNT = "document.querySelectorAll('h2').length"
READY = "/\\d\\s*€\\s*\\/\\s*[A-Za-z]/.test(document.body.innerText)"


def category_urls(f: JSONFetcher) -> list[str]:
    xml = f.get_text(BASE + "/sitemap.xml") or ""
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
    subs = [u for u in locs if u.endswith(".xml")]
    for u in subs[:30]:  # índice de sitemaps: abrimos los hijos
        locs += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", f.get_text(u) or "")
    cats = sorted({u for u in locs if CAT_RE.match(u)})
    log.info("Condis: %d sitemaps, %d categorías", len(subs), len(cats))
    return cats


def image_url(src: str | None) -> str | None:
    """/_next/image?url=https%3A%2F%2Fcdn.condis.es%2F...111006.jpg&w=384 -> https://cdn.condis.es/...111006.jpg"""
    if not src or src.startswith("data:"):
        return None
    if "/_next/image" in src:
        src = (parse_qs(urlsplit(src).query).get("url") or [""])[0]
    return urljoin(BASE, src) if src else None


def product_id(image: str | None, href: str | None, name: str) -> str:
    m = re.search(r"/p/([^/]+)", href or "") or re.search(r"/(\d{4,9})[^/]*\.\w{3,4}$", (image or "").split("?")[0])
    return m.group(1) if m else name


def promo_text(strings: list[str]) -> str | None:
    """La promoción es lo que queda de la tarjeta al quitar nombre, precios y botones."""
    for t in strings:
        t = re.sub(r"\s+", " ", t.split(",prod")[0]).strip(" ,.")
        if not t or NOISE.match(t):
            continue
        m = re.fullmatch(r"(\d+)\s*[xX]\s*(\d+)", t)
        if m and not (int(m[2]) < int(m[1]) <= 12):  # "33x33" o "4x90" son medidas, no ofertas
            continue
        return t[:60]
    return None


def make(pid, name, price, ppu=None, ref=None, prev=None, promo=None, img=None, url=None, brand=None, ean=None, cat=None) -> Product | None:
    if not (pid and name and price):
        return None
    d = DTO_RE.search(promo or "")
    if d and to_float(d[1]) < price:  # descuento directo por unidad: el precio que se paga es el ya rebajado
        off = to_float(d[1])
        prev = max(prev or 0, price)
        ppu = round(ppu * (price - off) / price, 2) if ppu else None
        price = round(price - off, 2)
        promo = f"Descuento de {off:.2f} € por unidad".replace(".", ",")
    size, unit = parse_size(name)
    name = re.sub(r"\s+", " ", name).strip()
    nice = name[:1].upper() + name[1:].lower() if (name.isupper() or name.islower()) else name
    return fix_size(Product(
        store="condis", store_product_id=str(pid), name=nice, price=price, brand=brand, ean=ean, category=cat, size=size,
        size_unit=unit, price_per_unit=ppu, reference_unit=ref, previous_price=prev if prev and prev > price else None,
        promo=promo, image=img, url=url))


def from_cards(soup, cat) -> list[Product]:
    out, seen = [], set()
    for h in soup.find_all(["h2", "h3"]):
        name = h.get_text(" ", strip=True)
        card, m, text = None, None, ""
        for up in h.parents:  # subimos hasta el bloque que tenga el precio, sin salir nunca de la tarjeta:
            if up.name in ("body", "main", "html", "[document]") or len(up.find_all(["h2", "h3"])) > 1:
                break         # un bloque con dos títulos ya contiene otro producto y su precio no es el nuestro
            card, text = up, up.get_text(" ", strip=True)
            m = PRICE_RE.search(text)
            if m:
                break
        plain = None if m else ONLY_PRICE_RE.search(BEFORE_RE.sub("", text.replace(name, "")))
        if card is None or not (m or plain):
            continue
        a, img = card.find("a", href=True), card.find("img")
        src = image_url(img.get("src") if img else None)
        pid = product_id(src, a["href"] if a else None, name)
        if pid in seen:
            continue
        seen.add(pid)
        b = BEFORE_RE.search(text)
        promo = promo_text([t for t in card.stripped_strings if t.lower() != name.lower()])
        p = make(pid, name, to_float((m or plain).group(1)), to_float(m.group(2)) if m else None, UNIT.get(m.group(3).lower()) if m else None,
                 to_float(b.group(1)) if b else None, promo, src, urljoin(BASE, a["href"]) if a else None, cat=cat)
        if p:
            out.append(p)
    return out


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def extras(captured) -> dict[str, dict]:
    """Marca y código de barras por producto, si aparecen en las respuestas JSON de la página."""
    out: dict[str, dict] = {}
    for _, data in captured:
        for d in _walk(data):
            code = d.get("code") or d.get("id") or d.get("sku")
            if not code or not d.get("name"):
                continue
            brand = next((d[k] for k in ("brand", "brandName", "manufacturer", "marca") if d.get(k)), None)
            if isinstance(brand, dict):
                brand = brand.get("name")
            ean = next((str(d[k]) for k in ("ean", "gtin", "ean13", "barcode") if d.get(k)), None)
            if brand or ean:
                out[str(code)] = {"brand": brand if isinstance(brand, str) else None, "ean": ean if ean and re.fullmatch(r"\d{8,14}", ean) else None}
    return out


def _title(soup) -> str | None:
    h1 = soup.find("h1")
    return h1.get_text(strip=True) if h1 else None


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.8, 1.6)
    try:
        from .render import Renderer
        ctx = Renderer(BASE + "/", minutes=40)
        r = ctx.__enter__()
    except Exception as e:  # noqa: BLE001
        log.warning("Sin navegador (%s): se leen los 24 primeros productos de cada categoría.", str(e).splitlines()[0])
        ctx = r = None
    try:
        with JSONFetcher(BASE + "/") as f:
            for url in category_urls(f):
                if f.blocked or r is not None and r.blocked:
                    break
                polite.wait()
                html, info = None, {}
                if r is not None and not r.out_of_time and r.open(url, ready=READY):
                    r.load_all(COUNT)
                    html, info = r.html(), extras(r.captured)
                html = html or f.get_text(url)
                if not html:
                    continue
                soup = BeautifulSoup(html, "html.parser")
                found, before = from_cards(soup, _title(soup)), len(out)
                for p in found:
                    x = info.get(p.store_product_id) or {}
                    p.brand, p.ean = p.brand or x.get("brand"), p.ean or x.get("ean")
                    out.setdefault(p.store_product_id, p)
                log.info("%s: %d productos, +%d (total %d)", url.replace(BASE, ""), len(found), len(out) - before, len(out))
    finally:
        if ctx is not None:
            ctx.__exit__(None, None, None)
    return list(out.values())
