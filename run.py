"""Ejecuta los scrapers y deja los datos en data/.

Uso:
    python run.py                      # todas las cadenas activas
    python run.py mercadona            # solo una
    python run.py mercadona --details  # Mercadona con marca y EAN (más lento la primera vez)

Salida:
    data/latest/<cadena>.json          último catálogo completo
    data/history/AAAA-MM-DD/<cadena>.csv.gz   foto diaria para ver la evolución de precios
"""
from __future__ import annotations

import argparse
import csv
import gzip
import logging
import sys
from datetime import date
from pathlib import Path

from scrapers import aldi, ametller, bonarea, bonpreu, carrefour, condis, dia, lidl, mercadona, plusfresc, vtex
from scrapers.common import Product, clean_previous, save_json

DATA = Path(__file__).parent / "data"
SCRAPERS = {
    "mercadona": lambda a: mercadona.scrape(details=a.details, cache_path=DATA / "cache" / "mercadona_details.json"),
    "dia": lambda a: dia.scrape(),
    "bonpreu": lambda a: bonpreu.scrape("bonpreu"),
    "alcampo": lambda a: bonpreu.scrape("alcampo"),
    "carrefour": lambda a: carrefour.scrape(),
    "condis": lambda a: condis.scrape(),
    "aldi": lambda a: aldi.scrape(),
    "bonarea": lambda a: bonarea.scrape(),
    "ametller": lambda a: ametller.scrape(),
    "lasirena": lambda a: vtex.scrape("lasirena"),
    "lidl": lambda a: lidl.scrape(),
    "plusfresc": lambda a: plusfresc.scrape(),
}
# Dia y Bonpreu-Esclat bloquean las peticiones automáticas: no se ejecutan salvo que se pidan
# expresamente (python run.py dia), por ejemplo si llegamos a un acuerdo de datos con ellas.
# Carrefour: con permiso de la cadena (dic. 2026). Aldi, Lidl, Ametller, La Sirena, bonÀrea, Condis y Plusfresc: su
# robots.txt permite leer los precios (o no tienen); si alguna bloquea o pide que no lo hagamos, se quita de aquí.
DEFAULT = ["mercadona", "aldi", "lasirena", "ametller", "lidl", "carrefour", "bonarea", "condis", "plusfresc"]
MIN_EXPECTED = {"mercadona": 2000, "dia": 1000, "bonpreu": 1000, "alcampo": 1000, "carrefour": 2000, "condis": 500,
                "aldi": 500, "ametller": 500, "lasirena": 150, "bonarea": 400, "lidl": 15, "plusfresc": 500}  # por debajo, algo ha fallado: no se sobrescribe


def write_history(store: str, products: list[Product]):
    day = DATA / "history" / date.today().isoformat()
    day.mkdir(parents=True, exist_ok=True)
    fields = ["store_product_id", "name", "brand", "price", "price_per_unit", "reference_unit", "previous_price", "promo"]
    with gzip.open(day / f"{store}.csv.gz", "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for p in products:
            w.writerow(p.to_dict())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stores", nargs="*", default=DEFAULT)
    ap.add_argument("--details", action="store_true", help="Mercadona: pedir marca y EAN de productos nuevos")
    ap.add_argument("--force", action="store_true", help="guardar aunque salgan pocos productos")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    failed = []
    for store in a.stores:
        try:
            products = SCRAPERS[store](a)
        except Exception:  # noqa: BLE001
            logging.exception("Fallo en %s", store)
            failed.append(store)
            continue
        if len(products) < MIN_EXPECTED.get(store, 1) and not a.force:
            logging.error("%s: solo %d productos (mínimo esperado %d). No se guarda.", store, len(products), MIN_EXPECTED[store])
            failed.append(store)
            continue
        clean_previous(products)
        save_json(products, DATA / "latest" / f"{store}.json")
        write_history(store, products)
    if failed:
        logging.error("Cadenas con problemas: %s", ", ".join(failed))
    # Solo falla el job si no se ha podido actualizar ninguna cadena
    return 1 if len(failed) == len(a.stores) else 0


if __name__ == "__main__":
    sys.exit(main())
