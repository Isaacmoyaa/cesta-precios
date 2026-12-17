"""Genera datos DE EJEMPLO (precios inventados) para probar la web sin haber ejecutado los scrapers.

Uso: python tools/demo_data.py /tmp/demo   ->  luego: python build_web_data.py --src /tmp/demo
La web muestra un aviso de "datos de ejemplo" cuando se usan estos datos.
"""
import json
import random
import sys
from pathlib import Path

random.seed(7)
OWN = {"mercadona": "Hacendado", "dia": "Dia", "bonpreu": "Bonpreu"}
F = {"mercadona": 1.0, "dia": 1.04, "bonpreu": 1.08}
# nombre base, tamaño, unidad, precio base, marcas de fabricante [(marca, factor, ean)]
ITEMS = [
    ("Leche semidesnatada", 1, "l", 0.92, [("Central Lechera Asturiana", 1.45, "8410297112041"), ("Puleva", 1.4, "8410297170058")]),
    ("Leche entera", 1, "l", 0.95, [("Puleva", 1.4, "8410297170034")]),
    ("Huevos camperos L 12 uds", 12, "ud", 3.10, []),
    ("Yogur natural pack 8 x 125 g", 1, "kg", 1.60, [("Danone", 1.9, "8480000123456")]),
    ("Aceite de oliva virgen extra 1 l", 1, "l", 8.95, [("Carbonell", 1.2, "8410010001019"), ("Coosur", 1.15, "8410010004021")]),
    ("Pan de molde blanco 460 g", 0.46, "kg", 1.15, [("Bimbo", 1.75, "8480017019014")]),
    ("Macarrones 500 g", 0.5, "kg", 0.85, [("Gallo", 1.6, "8410154000117"), ("Barilla", 1.8, "8076802085738")]),
    ("Tomate triturado 400 g", 0.4, "kg", 0.70, [("Orlando", 1.5, "8410066015015")]),
    ("Atún claro en aceite de oliva pack 3 x 52 g", 0.156, "kg", 2.95, [("Calvo", 1.6, "8410009010116")]),
    ("Café molido natural 250 g", 0.25, "kg", 2.90, [("Marcilla", 1.5, "8410091013023")]),
    ("Cerveza lata pack 6 x 33 cl", 1.98, "l", 2.95, [("Estrella Damm", 1.6, "8410793286015"), ("Mahou Cinco Estrellas", 1.55, "8412598000072")]),
    ("Refresco de cola 2 l", 2, "l", 1.10, [("Coca-Cola", 2.0, "5449000000439")]),
    ("Detergente líquido 40 lavados", 40, "ud", 6.50, [("Ariel", 1.7, "8001090335178")]),
    ("Papel higiénico doble capa 12 rollos", 12, "ud", 4.10, [("Scottex", 1.4, "5029053038346")]),
]
FRESH = [("Plátano de Canarias", 1, "kg", 2.20), ("Pechuga de pollo fileteada", 1, "kg", 6.80), ("Tomate pera", 1, "kg", 2.10)]
PROMOS = {("dia", "Ariel"): "2x1", ("bonpreu", "Estrella Damm"): "3x2", ("dia", "Coca-Cola"): "2ª unidad -50%",
          ("bonpreu", "Bonpreu|Leche semidesnatada"): "6x5", ("mercadona", "Bimbo"): None}


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for store, own in OWN.items():
        rows, n = [], 0
        def add(name, brand, size, unit, price, ean=None, promo=None):
            nonlocal n
            n += 1
            rows.append({"store": store, "store_product_id": f"{store[:2]}{n:04d}", "name": name, "brand": brand, "ean": ean,
                         "price": round(price, 2), "size": size, "size_unit": unit,
                         "price_per_unit": round(price / size, 2), "reference_unit": unit, "promo": promo,
                         "subcategory": "Ejemplo", "image": None, "scraped_at": "2026-12-17T05:20:00+00:00"})
        for base, size, unit, p, brands in ITEMS:
            add(f"{base} {own}", own, size, unit, p * F[store] * random.uniform(.94, 1.06), promo=PROMOS.get((store, f"{own}|{base}")))
            for b, fac, ean in brands:
                if random.random() < (0.55 if store == "mercadona" else 0.85):
                    add(f"{base} {b}", b, size, unit, p * fac * (1 + (F[store] - 1) / 2) * random.uniform(.95, 1.05), ean, PROMOS.get((store, b)))
        for base, size, unit, p in FRESH:
            add(base, None, size, unit, p * F[store] * random.uniform(.9, 1.1))
        (out / f"{store}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (out / "_demo").write_text("true")
    print("Datos de ejemplo en", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/demo"))
