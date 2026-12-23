"""Los textos de oferta que escriben las cadenas y lo que tienen que querer decir."""
import json
import unittest
from collections import Counter
from pathlib import Path

import ofertas


class Leer(unittest.TestCase):
    def ver(self, casos, precio=3.0, **k):
        for texto, espera in casos.items():
            self.assertEqual(ofertas.leer(texto, precio, **k), espera, texto)

    def test_llevar_n_y_pagar_m(self):
        self.ver({"3x2": {"t": "nxm", "n": 3, "m": 2}, "2x1": {"t": "nxm", "n": 2, "m": 1}, "4x3": {"t": "nxm", "n": 4, "m": 3}, "3 x 2 en cafés": {"t": "nxm", "n": 3, "m": 2},
                  "Llévate 3 y paga 2": {"t": "nxm", "n": 3, "m": 2}, "Emporta't 3 i paga'n 2": {"t": "nxm", "n": 3, "m": 2}, "2ª unidad gratis": {"t": "nxm", "n": 2, "m": 1}})

    def test_segunda_unidad(self):
        for t in ("2ª unidad -70%", "2ªu 70%", "2ªu - 70%", "Segunda Unidad 70%", "2ª ud al -70%", "2ª UD AL 70%", "La 2ª unitat al 70%", "2ª unidad 70% croquetas"):
            self.assertEqual(ofertas.leer(t, 5), {"t": "seg", "d": .7}, t)

    def test_varias_unidades_a_un_precio(self):
        self.ver({"2x5€": {"t": "lote", "n": 2, "p": 5}, "2x5,50 €": {"t": "lote", "n": 2, "p": 5.5}, "2 uds por 5€": {"t": "lote", "n": 2, "p": 5}, "Dto 1.39€ comprando 2 unidades": {"t": "lote", "n": 2, "p": 4.61},
                  "A partir de 3 unidades, 2,50 € la unidad": {"t": "cada", "n": 3, "p": 2.5},
                  "Oferta comprando varias: 0,89 € cada una (A partir de 4 unitats)": {"t": "cada", "n": 4, "p": 0.89}, "Oferta comprando varias: 2,25 € cada una (Emporta't 4 i paga'n 3)": {"t": "nxm", "n": 4, "m": 3},
                  "2x7€": None, "2x6€": None})   # dos a 3 € ya cuestan 6 €: no es una oferta

    def test_lo_que_no_se_puede_calcular_se_ensena_pero_no_cuenta(self):
        self.ver({"Oferta comprando varias: 0,89 € cada una": {"t": "info", "x": "Llevando varias, 0,89 € cada una"}, "Bajada de precio": {"t": "info", "x": "Bajada de precio"}, "-50%": {"t": "info", "x": "-50%"}})
        self.assertEqual(ofertas.leer("acumulas 1,20 € en la tarjeta", 3, cadena="caprabo"), {"t": "info", "x": "acumulas 1,20 € en la tarjeta", "club": "tarjeta Caprabo"})
        self.assertEqual(ofertas.leer("2ª unidad -70% (se acumula en la tarjeta)", 3, cadena="caprabo")["t"], "info")

    def test_lo_que_no_es_una_oferta(self):
        self.ver({"No incluido en Prime": None, "48h de antelación": None, "": None, None: None})

    def test_descuento_directo(self):
        self.assertIsNone(ofertas.leer("Descuento de 3,76 € por unidad", 19.49, 23.25))       # ya está en el precio
        self.assertEqual(ofertas.leer("-20%", 3, folleto=True), {"t": "pct", "d": .2})

    def test_solo_para_socios(self):
        f = lambda **k: ofertas.preparar({"price": 3.99, "store": "lidl", **k})
        self.assertEqual(f(previous_price=5.75, promo="Con la app Lidl Plus (gratis)"), (5.75, None, {"t": "cada", "n": 1, "p": 3.99, "club": "Lidl Plus"}))
        self.assertEqual(f(store="ametller", price=2.5, promo="1,99 € con tarjeta Club"), (2.5, None, {"t": "cada", "n": 1, "p": 1.99, "club": "Club Ametller Origen"}))
        self.assertEqual(f(store="dia", price=2.5, promo="Club Dia: 1,99 €"), (2.5, None, {"t": "cada", "n": 1, "p": 1.99, "club": "Club Dia"}))
        self.assertEqual(f(previous_price=4.5, promo=None), (3.99, 4.5, None))


class DatosDeHoy(unittest.TestCase):
    """Con los precios guardados: si una cadena cambia la forma de escribir sus ofertas, lo vemos aquí."""

    def test_casi_todas_se_entienden(self):
        raros, total = Counter(), 0
        for f in (Path(__file__).parent.parent / "data" / "latest").glob("*.json"):
            for r in json.loads(f.read_text(encoding="utf-8")):
                if r.get("promo") and r.get("price"):
                    total += 1
                    o = ofertas.preparar(r)[2]
                    if o and o["t"] == "info" and not o.get("club") and not o["x"].startswith(("Llevando varias", "Bajada", "Precio rebajado", "Ha bajado")):
                        raros[(r["store"], o["x"])] += 1
        if total:
            self.assertLess(sum(raros.values()), max(20, .03 * total), raros.most_common(12))


if __name__ == "__main__":
    unittest.main()
