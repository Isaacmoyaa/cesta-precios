"""Lidl: no tiene catálogo online de alimentación, pero sí publica en su web las ofertas de cada semana
(ofertas semanales, súper finde, otras marcas, carne, pescado, fruta...), cada una con su precio.

Se parte de /c/alimentacion y se leen las páginas que enlaza. Su robots.txt permite /c/ y prohíbe las
direcciones con ?...offset=, id=, pageId= o sort=, que aquí no se usan. Los productos aparecen al bajar
por la página, así que se lee con un navegador normal (render.py).
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import Polite, Product, fix_size, parse_size, product_tiles, to_float
from .render import Renderer

log = logging.getLogger("cesta.lidl")
BASE = "https://www.lidl.es"
START = BASE + "/c/alimentacion/s10068374"
SECTION = re.compile(r"/c/(?:store/[\w-]+/a\d+|(?:frescos|despensa|panaderia|alesto|bebidas|congelados)[\w-]*/s\d+)$")
SKIP = re.compile(r"jardin|legends|folleto|receta", re.I)
TILE = r"/p/[^/?#]+/p(\d+)"
TITLE = re.compile(r"^(.*?)\s+por\s+(\d+(?:[.,]\d{1,2})?)\s*(?:EUR|€)$", re.I)
PRICE = re.compile(r"(\d+[.,]\d{2})\s*€")
VALID_FROM = re.compile(r"v[aá]lido\s+(?:a partir\s+)?(?:de|del|desde)\s+(?:el\s+)?(\d{1,2})[/.](\d{1,2})[/.](\d{4})", re.I)
END = re.compile(r"En tienda|Online|V[aá]lido|Disponible|Agotado|Ver m[aá]s", re.I)
READY = "document.querySelectorAll('a[href*=\"/p/\"]').length > 0"


def sections(html: str) -> list[str]:
    out = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        u = urljoin(BASE, a["href"].split("?")[0])
        if u.startswith(BASE) and SECTION.search(u) and not SKIP.search(u) and u not in out:
            out.append(u)
    return out


def base_size(text: str, name: str, price: float) -> tuple[float, float | None, str | None, float]:
    """Formato y precio del envase. "1 kg" en una malla de 3 kg quiere decir que el precio es por kilo."""
    text = text.split("(")[0]
    ns, nu = parse_size(name)
    if re.search(r"a granel", text, re.I):
        return price, 1.0, "kg", 1.0
    s, u = parse_size(re.sub(r"aprox\.?", "", text, flags=re.I))
    if s == 1 and u == "kg" and nu == "kg" and ns and ns > 1.05:
        return round(price * ns, 2), ns, nu, ns
    return (price, s, u, 1.0) if s else (price, ns, nu, 1.0)


def make(pid, name, brand, price, prev, base, plus, image, url, cat) -> Product:
    price, size, unit, k = base_size(base, name, price)
    prev = round(prev * k, 2) if prev and prev * k > price else None
    if brand and brand.lower() not in name.lower():
        name = f"{name} {brand}"
    return fix_size(Product(
        store="lidl", store_product_id=pid, name=name, brand=brand, price=price, previous_price=prev, category=cat, size=size, size_unit=unit,
        price_per_unit=round(price / size, 2) if size else None, reference_unit=unit,
        promo="Con la app Lidl Plus (gratis)" if plus else None, image=image, url=url))


def parse(html: str, today: date) -> list[Product]:
    soup = BeautifulSoup(html, "html.parser")
    h = soup.find("h1") or soup.find("h2")
    cat = h.get_text(" ", strip=True) if h else None
    out = {}
    for pid, href, node in product_tiles(soup, TILE):
        labels = [a.get("aria-label") or a.get("title") or a.get_text(" ", strip=True) for a in ([node] if node.name == "a" else node.find_all("a"))]
        m = next((m for t in labels if t and (m := TITLE.match(re.sub(r"\s+", " ", t).strip()))), None)
        if not m:
            continue  # sin precio en la web
        name, price = m[1].strip(), to_float(m[2])
        text = re.sub(r"\s+", " ", node.get_text(" ", strip=True)).replace(m[0], " ").strip()
        v = VALID_FROM.search(text)
        if v and date(int(v[3]), int(v[2]), int(v[1])) > today:
            continue  # todavía no ha empezado
        prices = [to_float(x) for x in PRICE.findall(text)]
        prev = next((x for x in prices if x > price), None)
        last = list(PRICE.finditer(text))
        rest = text[last[-1].end():] if last else ""
        rest = END.split(rest)[0]
        i = text.find(name)
        brand = text[:i].strip(" ·|") if 0 < i <= 40 else None
        brand = " ".join(w.capitalize() for w in brand.split()) if brand and not re.search(r"\d|€|%", brand) else None
        img = next((x for x in node.find_all("img") if x.get("src") or x.get("srcset") or x.get("data-src")), None)
        src = (img.get("src") or img.get("data-src") or img.get("srcset", "").split(" ")[0]) if img else ""
        out[pid] = make(pid, name, brand, price, prev, rest, "lidl plus" in text.lower(), urljoin(BASE, src) if src and not src.startswith("data:") else None,
                        urljoin(BASE, href.split("?")[0]), cat)
    for p in embedded(soup, today, cat):  # los que la página trae como datos y aún no ha pintado
        out.setdefault(p.store_product_id, p)
    return list(out.values())


def embedded(soup, today: date, cat: str | None):
    """Productos que vienen como JSON en los atributos data-* de la página."""
    def walk(o):
        if isinstance(o, dict):
            yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    for el in soup.find_all(True):
        for v in el.attrs.values():
            if not (isinstance(v, str) and v[:1] in "[{" and '"price"' in v):
                continue
            try:
                data = json.loads(v)
            except ValueError:
                continue
            for d in walk(data):
                pr, name = d.get("price"), d.get("fullTitle") or d.get("title") or d.get("name")
                url = next((x for x in (d.get("canonicalUrl"), d.get("canonicalPath"), d.get("url")) if isinstance(x, str)), "")
                m = re.search(TILE, url)
                if not (isinstance(pr, dict) and isinstance(name, str) and m and isinstance(pr.get("price"), (int, float)) and pr["price"] > 0):
                    continue
                start = d.get("storeStartDate") or 0
                if isinstance(start, (int, float)) and start > 0 and date.fromtimestamp(start / 1000 if start > 1e11 else start) > today:
                    continue
                base = next((x["text"] for k in ("packaging", "basePrice") if isinstance(x := pr.get(k), dict) and isinstance(x.get("text"), str)), "")
                img = d.get("image") if isinstance(d.get("image"), str) else None
                brand = d.get("brand", {}).get("name") if isinstance(d.get("brand"), dict) else None
                old = pr.get("oldPrice") if isinstance(pr.get("oldPrice"), (int, float)) else None
                yield make(m[1], name.strip(), brand, float(pr["price"]), old, base, "lidl plus" in json.dumps(d, ensure_ascii=False).lower(),
                           img, urljoin(BASE, url.split("?")[0]), cat)


STEP = """([y, move]) => { window.scrollTo(0, y); let n = 0;
  document.querySelectorAll('ul,ol,div').forEach(e => { const r = e.getBoundingClientRect();
    if (r.bottom > 0 && r.top < innerHeight && e.scrollWidth > e.clientWidth + 200 && /auto|scroll/.test(getComputedStyle(e).overflowX)) { e.scrollLeft += move * e.clientWidth; n++; } });
  return [document.body.scrollHeight, n]; }"""


def show_all(r: Renderer):
    """Baja poco a poco (y pasa los carruseles) para que la página pinte todos los productos."""
    y = 0
    for _ in range(60):
        height, carousels = r.page.evaluate(STEP, [y, 0])
        time.sleep(0.4)
        for _ in range(8 if carousels else 0):
            r.page.evaluate(STEP, [y, 0.7])
            time.sleep(0.25)
        y += 650
        if y > height or r.out_of_time:
            break


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite, today = Polite(1.0, 2.0), date.today()
    with Renderer(BASE + "/", minutes=15) as r:
        if not r.open(START):
            return []
        todo = sections(r.html())
        log.info("Lidl: %d páginas de alimentación", len(todo))
        for url in todo[:25]:
            polite.wait()
            if not r.open(url, ready=READY):
                log.info("%s: sin productos", url)
                if r.blocked:
                    break
                continue
            show_all(r)
            prods = parse(r.html(), today)
            for p in prods:
                out.setdefault(p.store_product_id, p)
            log.info("%s: %d productos con precio (total %d)", url.replace(BASE, ""), len(prods), len(out))
    return list(out.values())
