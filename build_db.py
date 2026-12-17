"""Construye data/cesta.db (SQLite) a partir de data/latest/*.json y del historial.

Tablas:
    products  -> catálogo actual de todas las cadenas (una fila por producto y cadena)
    prices    -> historial diario de precios (store, store_product_id, day, price, ...)
    stores    -> resumen por cadena

Uso: python build_db.py   (luego, por ejemplo: sqlite3 data/cesta.db)
"""
from __future__ import annotations

import csv
import gzip
import json
import sqlite3
from pathlib import Path

DATA = Path(__file__).parent / "data"
COLS = ["store", "store_product_id", "name", "brand", "ean", "category", "subcategory", "price", "size",
        "size_unit", "price_per_unit", "reference_unit", "packaging", "previous_price", "promo", "image", "url", "scraped_at"]


def build(db_path: Path = DATA / "cesta.db") -> Path:
    db_path.unlink(missing_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(f"""
        CREATE TABLE products ({", ".join(c + (" REAL" if c in ("price", "size", "price_per_unit", "previous_price") else " TEXT") for c in COLS)},
                               PRIMARY KEY (store, store_product_id));
        CREATE TABLE prices (store TEXT, store_product_id TEXT, day TEXT, price REAL, price_per_unit REAL,
                             previous_price REAL, promo TEXT, PRIMARY KEY (store, store_product_id, day));
        CREATE INDEX idx_products_name ON products(name);
        CREATE INDEX idx_products_ean ON products(ean);
    """)
    for f in sorted((DATA / "latest").glob("*.json")):
        rows = json.loads(f.read_text(encoding="utf-8"))
        con.executemany(f"INSERT OR REPLACE INTO products VALUES ({','.join('?' * len(COLS))})",
                        [[r.get(c) for c in COLS] for r in rows])
    for day_dir in sorted((DATA / "history").glob("*")):
        for f in day_dir.glob("*.csv.gz"):
            store = f.name.split(".")[0]
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                con.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)", [
                    (store, r["store_product_id"], day_dir.name, float(r["price"] or 0) or None,
                     float(r["price_per_unit"]) if r.get("price_per_unit") else None,
                     float(r["previous_price"]) if r.get("previous_price") else None, r.get("promo") or None)
                    for r in csv.DictReader(fh)])
    con.execute("""CREATE TABLE stores AS SELECT store, COUNT(*) AS products, MAX(scraped_at) AS updated,
                   SUM(promo IS NOT NULL) AS on_promo FROM products GROUP BY store""")
    con.commit()
    con.close()
    return db_path


if __name__ == "__main__":
    p = build()
    con = sqlite3.connect(p)
    for row in con.execute("SELECT * FROM stores"):
        print(row)
