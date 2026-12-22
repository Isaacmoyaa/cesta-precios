"""bonÀrea online (www.bonarea-online.com). No tiene robots.txt y sus precios se ven sin registrarse.

El menú de categorías viene en la página (/categorias/<nombre>/<código>), pero los productos los pinta
JavaScript, así que se leen con un navegador normal (render.py). Cada ficha trae el nombre (texto de la
foto), "7,62 €/u. (1,27 €/l)" y el formato: "6 l" o, si va a peso, "* aprox. 121 g".
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import Polite, Product, fix_size, parse_size, to_float
from .render import Renderer

log = logging.getLogger("cesta.bonarea")
BASE = "https://www.bonarea-online.com"
GROUPS = ("13_300", "13_310", "13_320", "13_330", "13_340", "13_350", "13_030")  # alimentación, cocinados, bebidas, droguería, higiene, perfumería y mascotas
CODE = re.compile(r"\b13_\d{3}(?:_\d{3}){1,3}\b")
PRICE = re.compile(r"(\d+(?:,\d{1,2})?)\s*€\s*/\s*(u|d|kg|l)\.?\s*(\*?)\s*\(\s*(\d+(?:,\d{1,2})?)\s*€\s*/\s*(kg|l|u)\.?\s*\)", re.I)
READY = "/€\\/(u|d|kg)/.test(document.body.innerText)"
COUNT = "(document.body.innerText.match(/€\\/(u|d|kg|l)\\.?\\*? ?\\(/g) || []).length"


def codes(html: str) -> set[str]:
    return {c for c in CODE.findall(html) if c.startswith(GROUPS)}


def parse(html: str) -> tuple[list[Product], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    cat = h1.get_text(" ", strip=True) if h1 else None
    out, seen = [], set()
    for img in soup.find_all("img", alt=True):
        name = re.sub(r"\s+", " ", img["alt"]).strip()
        if len(name) < 3:
            continue
        node = m = None
        for up in list(img.parents)[:8]:
            if len({i["alt"].strip().lower() for i in up.find_all("img", alt=True) if len(i["alt"].strip()) > 2}) > 1:
                break  # el bloque ya contiene otro producto: su precio no es el nuestro
            text = up.get_text(" ", strip=True)
            found = PRICE.findall(text)
            if len(found) > 1:  # ya abarca más de un producto
                break
            if found:
                node, m = up, PRICE.search(text)
                break
        if not m:
            continue
        # la foto lleva el código del artículo; si no, sirve el nombre
        raw = str(node)
        code = re.search(r"\b13_(\d{4,7})\b", raw) or re.search(r"/(\d{4,8})[^/\"']*\.(?:jpe?g|png|webp)", raw, re.I)
        pid = code.group(1) if code else re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if pid in seen:
            continue
        seen.add(pid)
        text = node.get_text(" ", strip=True)
        rest = text[m.end():]
        size, unit = parse_size(rest.replace(".", " ") if re.match(r"\s*\*?\s*aprox", rest) else rest)
        price, ref = to_float(m[1]), {"kg": "kg", "l": "l"}.get(m[5].lower(), "ud")
        src = img.get("src") or img.get("data-src") or ""
        link = node.find("a", href=re.compile("/online/producto/"))
        out.append(fix_size(Product(
            store="bonarea", store_product_id=pid, name=name, price=price, category=cat, size=size, size_unit=unit,
            price_per_unit=to_float(m[4]), reference_unit=ref,
            packaging="peso aproximado" if m[3] else None,
            promo="Bajada de precio" if re.search(r"bajada (de )?precio", text, re.I) else None,
            image=urljoin(BASE, src) if src and not src.startswith("data:") else None,
            url=urljoin(BASE, link["href"]) if link else None)))
    return out, cat


def scrape() -> list[Product]:
    out: dict[str, Product] = {}
    polite = Polite(0.6, 1.2)
    with Renderer(BASE + "/", minutes=30) as r:
        menu = codes(r.get_text(BASE + "/es") or "")
        if not menu and r.open(BASE + "/es"):
            menu = codes(r.html())
        todo, done = sorted(menu), set()
        log.info("bonÀrea: %d categorías en el menú", len(todo))
        while todo and not r.blocked and not r.out_of_time:
            code = todo.pop(0)
            if code in done:
                continue
            done.add(code)
            polite.wait()
            if not r.open(f"{BASE}/categorias/c/{code}", ready=READY):
                log.info("%s: sin productos", code)
                continue
            r.load_all(COUNT)
            html = r.html()
            prods, cat = parse(html)
            new = [p for p in prods if p.store_product_id not in out]
            for p in new:
                out[p.store_product_id] = p
            kids = sorted(c for c in codes(html) if c.startswith(code[:10]) and c not in done and c not in todo)
            todo = kids + todo  # subcategorías que aparecen al abrir una categoría
            log.info("%s %s: %d productos, %d nuevos (total %d)", code, cat, len(prods), len(new), len(out))
    return list(out.values())
