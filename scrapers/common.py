"""Utilidades compartidas por todos los scrapers: sesión HTTP educada y esquema común."""
from __future__ import annotations

import json
import logging
import random
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("cesta")

USER_AGENT = (
    "Mozilla/5.0 (compatible; cesta-precios/0.2; comparador de precios; "
    "+https://isaacmoyaa.github.io/cesta-precios/; estalviinteligent@gmail.com)"
)


@dataclass
class Product:
    """Un producto en un supermercado, con el mismo formato para todas las cadenas."""

    store: str                      # mercadona, dia, ...
    store_product_id: str           # id interno de la cadena
    name: str                       # nombre tal como lo muestra la cadena
    price: float                    # precio del artículo en €
    brand: str | None = None
    ean: str | None = None          # código de barras, si la cadena lo da
    category: str | None = None     # categoría principal
    subcategory: str | None = None
    size: float | None = None       # cantidad del envase (1.0, 0.5, 6 ...)
    size_unit: str | None = None    # l, kg, ud
    price_per_unit: float | None = None   # € por kg / l / ud
    reference_unit: str | None = None     # kg, l, ud
    packaging: str | None = None    # botella, brik, paquete ...
    previous_price: float | None = None   # precio anterior si está rebajado
    promo: str | None = None        # texto de la oferta (3x2, 2ª ud -50%, ...)
    image: str | None = None
    url: str | None = None
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        return asdict(self)


def session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=4, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET",))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9"})
    return s


class Polite:
    """Espera entre peticiones para no cargar las webs de las cadenas."""

    def __init__(self, min_s: float = 0.4, max_s: float = 1.0):
        self.min_s, self.max_s = min_s, max_s

    def wait(self):
        time.sleep(random.uniform(self.min_s, self.max_s))


def to_float(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("€", "").replace("\xa0", "").strip()
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


UNIT_ALIASES = {"l": "l", "litro": "l", "litros": "l", "lt": "l", "ml": "ml", "cl": "cl",
                "kg": "kg", "kilo": "kg", "kilos": "kg", "g": "g", "gr": "g", "grs": "g",
                "ud": "ud", "uds": "ud", "unidad": "ud", "unidades": "ud", "u": "ud", "docena": "docena"}


def norm_unit(u: str | None) -> str | None:
    if not u:
        return None
    return UNIT_ALIASES.get(u.strip().lower().rstrip("."), u.strip().lower())


SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|grs|gr|g|litros|litro|l|ml|cl|uds|ud|unidades|unidad|u)\b", re.I)
_VOL = r"(\d+(?:[.,]\d+)?)\s*(kg|grs|gr|g|litros|litro|l|ml|cl)"
_UDS = r"(?:uds?|unidades|unidad|unid|uni|un|u|latas?|botellas?|botellines|bricks?|briks?|brics?|tarrinas?|sobres?|vasitos?|bolsitas?|packs?)"
# formatos con varias unidades: "6 x 1 L", "12 latas de 33 cl", "4 u. de 125 g" / "25 cl pack 6 unidades", "125 g x 4 uds"
MULTI_RES = (
    re.compile(r"(?<![\d.,])(\d{1,2})\s*[x×*]\s*" + _VOL + r"\b", re.I),
    re.compile(r"(?<![\d.,])(\d{1,2})\s*" + _UDS + r"\.?\s*(?:de|x)\s*" + _VOL + r"\b", re.I),
)
MULTI_AFTER = re.compile(_VOL + r"\b\.?\s*(?:lata|botella|brick)?\s*(?:pack|x|-|·|paq\.?|p-)?\s*(?:de\s*)?(?<![\d.,])(\d{1,2})\s*" + _UDS + r"\b", re.I)


# "queso en lonchas 150 g 8 unidades", "detergente en cápsulas 640 g 24 unidades": el peso ya es el total
TOTAL = re.compile(r"\b(?:lonch|llesqu|c[aá]psul|pastill|rebanad)", re.I)
# "bolsa de basura 30 l 20 unidades", "pañal 9-14 kg 58 unidades": lo que se compra son unidades
COUNTED = re.compile(r"\b(?:bolsas?|sacos?|bosses|bossa) (?:de |d')?(?:basur|escombr|ba[ñn]o|recicla)|\bpa[ñn]al|\bpants\b|\bbraguita", re.I)


def _to_base(n: float, u: str) -> tuple[float, str]:
    u = norm_unit(u)
    if u == "l" and n >= 100:                                            # "1750 l" de refresco son mililitros
        return round(n / 1000, 4), "l"
    if u == "g":
        return round(n / 1000, 4), "kg"
    if u == "ml":
        return round(n / 1000, 4), "l"
    if u == "cl":
        return round(n / 100, 4), "l"
    return n, u


def parse_size(text: str) -> tuple[float | None, str | None]:
    """Saca '500 g' -> (0.5, 'kg'), '1,5 l' -> (1.5, 'l'), '6 uds' -> (6, 'ud'), '6 x 1 L' -> (6, 'l'),
    '25 cl pack 6 unidades' -> (1.5, 'l'), '4 u. de 125 g' -> (0.5, 'kg')."""
    text = text or ""
    if COUNTED.search(text) and (m := re.search(r"(?<![\d.,/-])(\d{1,3})\s*(?:uds?|unidades|unidad|unitats|u)\b", text, re.I)):
        return int(m[1]), "ud"
    for rx in MULTI_RES:
        m = rx.search(text)
        if m:
            s, u = _to_base(to_float(m.group(2)), m.group(3))
            return round(int(m.group(1)) * s, 3), u
    m = MULTI_AFTER.search(text)
    if m and int(m.group(3)) > 1 and not TOTAL.search(text):
        s, u = _to_base(to_float(m.group(1)), m.group(2))
        return round(int(m.group(3)) * s, 3), u
    best = None
    for m in SIZE_RE.finditer(text):  # la última coincidencia suele ser el formato; peso o volumen antes que unidades
        n, u = _to_base(to_float(m.group(1)), m.group(2))
        if n and (best is None or u != "ud" or best[1] == "ud"):
            best = (n, u)
    return best or (None, None)


def fix_size(p: "Product") -> "Product":
    """Cuadra formato y precio por unidad: si la cadena da €/kg o €/l, el formato es precio ÷ €/unidad.

    Corrige dos fallos habituales: nombres sin el peso total ("3 unidades" de 200 ml) y precios por
    unidad mal puestos en origen por un factor 10, 100 o 1000."""
    ppu, ref = p.price_per_unit, p.reference_unit
    if ppu and ref in ("kg", "l"):
        calc = p.price / ppu
        if p.size and p.size_unit == ref:
            r = p.size / calc
            if 0.9 <= r <= 1.1:
                return p
            if r >= 1.8 and not TOTAL.search(p.name) and any(rx.search(p.name) for rx in (*MULTI_RES, MULTI_AFTER)):  # "4 x 75 g": la cadena ha contado una sola unidad
                p.price_per_unit = round(p.price / p.size, 2)
                return p
            if any(0.9 <= r / f <= 1.1 for f in (10, 100, 1000, 0.1, 0.01, 0.001)):
                p.price_per_unit = round(p.price / p.size, 2)
                return p
        p.size, p.size_unit = round(calc, 3), ref
    elif p.size and p.size_unit in ("kg", "l") and (not ref or ref == "ud"):
        p.price_per_unit, p.reference_unit = round(p.price / p.size, 2), p.size_unit
    elif p.size and p.size_unit == "ud" and not ref:
        p.price_per_unit, p.reference_unit = round(p.price / p.size, 2), "ud"
    return p


def clean_previous(products: list["Product"]) -> int:
    """Quita los precios "de antes" que en realidad son el precio por kilo o litro, o que no son creíbles.

    Una rebaja del 50 % en un envase de medio kilo coincide por casualidad: solo se quita si le pasa a muchos."""
    def is_base(p):
        if not (p.previous_price and p.size and p.size_unit in ("kg", "l")):
            return False
        base = p.price / p.size
        return any(abs(p.previous_price - b) <= max(0.011, 0.006 * b) for b in (base, base / 10))
    bad = [p for p in products if is_base(p)]
    if len(bad) <= max(5, 0.02 * len(products)):
        bad = []
    bad += [p for p in products if p.previous_price and p.previous_price > 3 * p.price and not p.promo and p not in bad]
    for p in bad:
        p.previous_price = None
    if bad:
        log.warning("%s: %d precios «de antes» descartados", bad[0].store, len(bad))
    return len(bad)


PRICE_IN = re.compile(r"\d[.,]\d{2}")


def product_tiles(soup, pattern: str, limit: int = 900):
    """(id, url, bloque) de cada producto de una página: el bloque más grande que solo enlaza a ese producto.

    `pattern` es una expresión regular con el id del producto en el primer grupo. No depende de los
    nombres de las clases CSS, que las webs cambian a menudo."""
    rx = re.compile(pattern)
    ids: dict[int, set] = {}
    links = []
    for a in soup.find_all("a", href=True):
        m = rx.search(a["href"])
        if not m:
            continue
        links.append((m.group(1), a))
        for node in (a, *a.parents):
            ids.setdefault(id(node), set()).add(m.group(1))
    seen = set()
    for pid, a in links:
        if pid in seen:
            continue
        seen.add(pid)
        node = a
        heads = 0
        for up in a.parents:
            if up.name in ("body", "main", "html", "[document]") or ids[id(up)] != {pid} or len(up.get_text(" ", strip=True)) > limit:
                break
            n = len(up.find_all(["h1", "h2", "h3", "h4", "h5"]))
            if heads and n > heads and PRICE_IN.search(node.get_text(" ", strip=True)):
                break  # el bloque ya está completo: lo siguiente es el título de la sección
            node, heads = up, n
        yield pid, a["href"], node


def save_json(products: list[Product], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump([p.to_dict() for p in products], f, ensure_ascii=False, indent=0)
    log.info("Guardados %d productos en %s", len(products), path)
