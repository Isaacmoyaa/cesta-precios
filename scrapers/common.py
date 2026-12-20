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


SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|g|gr|l|ml|cl|ud|uds|unidades)\b", re.I)


MULTI_RE = re.compile(r"(\d+)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*(kg|g|gr|l|ml|cl)\b", re.I)


def parse_size(text: str) -> tuple[float | None, str | None]:
    """Saca '500 g' -> (0.5, 'kg'), '1,5 l' -> (1.5, 'l'), '6 uds' -> (6, 'ud'), '6 x 1 L' -> (6, 'l')."""
    mm = MULTI_RE.search(text or "")
    if mm:
        n, size = int(mm.group(1)), to_float(mm.group(2))
        s, u = parse_size(f"{size} {mm.group(3)}")
        return (round(n * s, 3), u) if s else (None, None)
    m = None
    for m in SIZE_RE.finditer(text or ""):
        pass  # nos quedamos con la última coincidencia (suele ser el formato)
    if not m:
        return None, None
    n, u = to_float(m.group(1)), norm_unit(m.group(2))
    if u == "g":
        return n / 1000, "kg"
    if u == "ml":
        return n / 1000, "l"
    if u == "cl":
        return n / 100, "l"
    return n, u


def save_json(products: list[Product], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump([p.to_dict() for p in products], f, ensure_ascii=False, indent=0)
    log.info("Guardados %d productos en %s", len(products), path)
