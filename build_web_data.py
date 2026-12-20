"""Prepara los datos que usa la web: web/data/catalog.json

- Catálogo compacto de todas las cadenas (solo los campos que necesita la web).
- Equivalencias entre productos para "Máximo ahorro":
    same: el mismo producto en otra cadena (mismo EAN).
    alt:  productos parecidos (mismo tipo y formato) de otras marcas, en cualquier cadena.

Uso: python build_web_data.py [--src data/latest] [--out web/data/catalog.json]
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

STORES = [  # orden en la web; las que no tienen datos aparecen como "próximamente"
    ("mercadona", "Mercadona"), ("carrefour", "Carrefour"), ("condis", "Condis"), ("dia", "Dia"),
    ("bonpreu", "Bonpreu-Esclat"), ("alcampo", "Alcampo"), ("consum", "Consum"),
    ("lidl", "Lidl"), ("plusfresc", "Plusfresc"),
]
OWN_BRANDS = {"hacendado", "deliplus", "bosque", "verde", "compy", "dia", "seleccion", "bonpreu", "esclat",
              "auchan", "alcampo", "producto", "economico", "collection", "carrefour", "condis", "consum", "milbona", "plusfresc", "lactea", "al", "punto"}
STOP = {"de", "del", "la", "el", "los", "las", "en", "con", "y", "a", "al", "para", "por", "pack", "paquete",
        "botella", "brik", "lata", "bote", "bolsa", "tarrina", "garrafa", "caja", "frasco", "bandeja", "ud", "uds",
        "unidad", "unidades", "g", "kg", "ml", "l", "cl", "x", "en", "cartro", "brick", "brik", "ampolla", "llauna", "paquet", "safata", "unitats", "u", "i", "de", "d", "amb"}
# Bonpreu-Esclat nombra en catalán: se traduce al castellano para emparejar con el resto
CA_ES = {
    "llet": "leche", "sencera": "entera", "ous": "huevos", "ou": "huevo", "pa": "pan", "motlle": "molde", "oli": "aceite",
    "arros": "arroz", "tonyina": "atun", "cafe": "cafe", "galetes": "galletas", "galeta": "galleta", "cervesa": "cerveza",
    "aigua": "agua", "detergent": "detergente", "paper": "papel", "higienic": "higienico", "pollastre": "pollo", "pit": "pechuga",
    "platan": "platano", "platans": "platanos", "tomaquet": "tomate", "tomaquets": "tomates", "patates": "patatas", "patata": "patata",
    "iogurt": "yogur", "iogurts": "yogures", "formatge": "queso", "mantega": "mantequilla", "sucre": "azucar", "farina": "harina",
    "xocolata": "chocolate", "suc": "zumo", "taronja": "naranja", "poma": "manzana", "pomes": "manzanas", "pastanaga": "zanahoria",
    "ceba": "cebolla", "all": "ajo", "enciam": "lechuga", "sense": "sin", "vi": "vino", "negre": "tinto", "blanc": "blanco",
    "refresc": "refresco", "sabo": "jabon", "xampu": "champu", "rentavaixelles": "lavavajillas", "suavitzant": "suavizante",
    "lleixiu": "lejia", "macarrons": "macarrones", "cigrons": "garbanzos", "llenties": "lentejas", "mongetes": "alubias",
    "pernil": "jamon", "cuit": "cocido", "gall": "pavo", "dindi": "pavo", "porc": "cerdo", "vedella": "ternera", "peix": "pescado",
    "salmo": "salmon", "lluc": "merluza", "gambes": "gambas", "olives": "aceitunas", "maionesa": "mayonesa", "fregit": "frito",
    "triturat": "triturado", "cereals": "cereales", "civada": "avena", "mel": "miel", "melmelada": "mermelada",
    "magdalenes": "magdalenas", "natural": "natural", "desnatat": "desnatado", "ratllat": "rallado", "tallat": "cortado",
    "llesques": "lonchas", "talls": "lonchas", "amb": "con", "gas": "gas", "fruits": "frutos", "secs": "secos",
    "ametlles": "almendras", "nous": "nueces", "congelat": "congelado", "congelada": "congelada", "verdures": "verduras",
    "espinacs": "espinacas", "carbasso": "calabacin", "pebrot": "pimiento", "cogombre": "pepino", "bolets": "setas",
    "xampinyons": "champiñones", "llegums": "legumbres", "sopa": "sopa", "brou": "caldo", "conserva": "conserva",
    "panses": "pasas", "llimona": "limon", "maduixes": "fresas", "raim": "uva", "pera": "pera", "meló": "melon", "melo": "melon",
    "sindria": "sandia", "pinya": "piña", "alvocat": "aguacate", "carn": "carne", "picada": "picada", "botifarra": "butifarra",
    "salsitxes": "salchichas", "llom": "lomo", "costella": "costilla", "embotit": "embutido", "fuet": "fuet", "crema": "crema",
    "nata": "nata", "flam": "flan", "gelat": "helado", "gelats": "helados", "aperitiu": "aperitivo", "pizza": "pizza",
}
NUM = re.compile(r"^\d+([.,]\d+)?(x\d+([.,]\d+)?)?(g|gr|kg|ml|cl|l|%|u|ud|uds)?$")
MIN_SCORE = 0.76
# palabras que cambian el producto: si solo una de las dos lo dice, no son equivalentes
CRITICAL = {"sin", "lactosa", "gluten", "light", "extra", "eco", "ecologico", "bio", "integral", "desnatada",
            "semidesnatada", "entera", "zero", "descafeinado", "virgen", "fresco", "congelado", "azucar", "0%", "sal",
            "vegetal", "cabra", "oveja", "infantil", "bebe", "talla", "blanca", "color", "negro", "rubio"}
MAX_ALT = 8


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def head(name: str, brand: str | None) -> str:
    """Primera palabra con significado: suele ser el tipo de producto (leche, champú, macarrones...)."""
    t = re.findall(r"[a-z0-9%.,]+", strip_accents(name.lower()))
    for raw in t:
        w = next(iter(tokens(raw, brand)), None)
        if w:
            return w
    return ""


def tokens(name: str, brand: str | None) -> frozenset[str]:
    t = re.findall(r"[a-z0-9%.,]+", strip_accents(name.lower()))
    b = set(re.findall(r"[a-z0-9]+", strip_accents((brand or "").lower())))
    out = set()
    for raw in t:
        w = CA_ES.get(raw, raw)
        if len(w) > 4 and w.endswith(("ones", "ales", "eres")):  # plurales simples
            w = w[:-2]
        elif len(w) > 4 and w.endswith("s"):
            w = w[:-1]
        if {raw, w} & (STOP | OWN_BRANDS | b) or NUM.match(w) or len(w) <= 1:
            continue
        out.add(w)
    return frozenset(out)


def size_ok(a, b) -> bool:
    if not a.get("size") or not b.get("size"):
        return True
    r = a["size"] / b["size"]
    return 0.85 <= r <= 1.18


def previous_prices(src: Path, store: str, today: str) -> dict[str, float]:
    """Último precio conocido de cada producto en un día anterior (data/history), para detectar bajadas."""
    hist = src.parent / "history"
    days = sorted(d.name for d in hist.glob("*") if d.is_dir() and d.name < today and (d / f"{store}.csv.gz").exists())
    if not days:
        return {}
    import csv
    import gzip
    with gzip.open(hist / days[-1] / f"{store}.csv.gz", "rt", encoding="utf-8") as fh:
        return {r["store_product_id"]: float(r["price"]) for r in csv.DictReader(fh) if r.get("price")}


def build(src: Path, out: Path):
    rows = []
    meta_stores = {}
    for sid, _ in STORES:
        f = src / f"{sid}.json"
        if not f.exists():
            continue
        data = [r for r in json.loads(f.read_text(encoding="utf-8")) if r.get("price")]
        today = max((r.get("scraped_at") or "")[:10] for r in data) if data else ""
        prev = previous_prices(src, sid, today)
        drops = 0
        for r in data:  # bajada de precio respecto al último día guardado: se muestra como oferta
            old = prev.get(str(r["store_product_id"]))
            if old and r["price"] < old * 0.99 and not r.get("previous_price"):
                r["previous_price"], r["promo"] = old, r.get("promo") or "Ha bajado de precio"
                drops += 1
        if drops:
            print(f"{sid}: {drops} bajadas de precio respecto al día anterior")
        meta_stores[sid] = {"n": len(data), "updated": max((r.get("scraped_at") or "" for r in data), default="")}
        rows += data

    # índices
    toks = [tokens(r["name"], r.get("brand")) for r in rows]
    heads = [head(r["name"], r.get("brand")) for r in rows]
    inv = defaultdict(list)
    for i, ts in enumerate(toks):
        for w in ts:
            inv[w].append(i)
    by_ean = defaultdict(list)
    for i, r in enumerate(rows):
        if r.get("ean"):
            by_ean[r["ean"]].append(i)

    # mismo producto de marca de fabricante en otra cadena sin EAN (Carrefour, Dia...):
    # misma marca, mismas palabras y mismo formato (±3 %)
    def brand_key(r, ts):
        b = strip_accents((r.get("brand") or "").lower()).strip()
        if not b or set(re.findall(r"[a-z0-9]+", b)) & OWN_BRANDS or not ts or not r.get("size"):
            return None
        return (b, ts, r.get("reference_unit") or "")
    by_brand = defaultdict(list)
    for i, r in enumerate(rows):
        k = brand_key(r, toks[i])
        if k:
            by_brand[k].append(i)

    same, alt = {}, {}
    for i, r in enumerate(rows):
        s = [j for j in by_ean.get(r.get("ean"), []) if j != i and rows[j]["store"] != r["store"]] if r.get("ean") else []
        k = brand_key(r, toks[i])
        if k:
            s += [j for j in by_brand[k] if j != i and j not in s and rows[j]["store"] != r["store"]
                  and abs(rows[j]["size"] / r["size"] - 1) <= 0.03]
        if s:
            same[i] = s
        ti = toks[i]
        if not ti:
            continue
        cand = defaultdict(int)
        for w in ti:
            post = inv[w]
            if len(post) > 3000:  # palabra demasiado común para buscar candidatos
                continue
            for j in post:
                cand[j] += 1
        need = 1 if len(ti) == 1 else 2
        scored = []
        for j, c in cand.items():
            if j == i or c < need or j in s:
                continue
            o = rows[j]
            if heads[j] != heads[i] or (o.get("reference_unit") or "") != (r.get("reference_unit") or "") or not size_ok(r, o):
                continue
            if (ti ^ toks[j]) & CRITICAL:
                continue
            sc = c / len(ti | toks[j])
            if sc >= MIN_SCORE:
                scored.append((-sc, o["price"], j))
        if scored:
            scored.sort()
            alt[i] = [j for _, _, j in scored[:MAX_ALT]]

    def row(r):
        return [r["store"], str(r["store_product_id"]), r["name"], r.get("brand") or "", r["price"],
                r.get("price_per_unit"), r.get("reference_unit") or "", r.get("size"), r.get("size_unit") or "",
                r.get("promo") or "", r.get("previous_price"), r.get("image") or "",
                (r.get("subcategory") or r.get("category") or "")]

    catalog = {
        "meta": {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stores": meta_stores,
                 "demo": bool(json.loads((src / "_demo").read_text()) if (src / "_demo").exists() else False)},
        "stores": [{"id": sid, "name": n, "available": sid in meta_stores} for sid, n in STORES],
        "fields": ["store", "id", "name", "brand", "price", "ppu", "ref", "size", "unit", "promo", "prev", "img", "cat"],
        "p": [row(r) for r in rows],
        "same": {str(k): v for k, v in same.items()},
        "alt": {str(k): v for k, v in alt.items()},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(rows)} productos, {len(same)} con el mismo producto en otra cadena, {len(alt)} con alternativas -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/latest")
    ap.add_argument("--out", default="web/data/catalog.json")
    a = ap.parse_args()
    build(Path(a.src), Path(a.out))
