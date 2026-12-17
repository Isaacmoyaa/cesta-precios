import json
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from scrapers import dia, mercadona
from scrapers.common import parse_size, to_float

FIX = Path(__file__).parent / "fixtures"


class Common(unittest.TestCase):
    def test_to_float(self):
        self.assertEqual(to_float("4,29 €"), 4.29)
        self.assertEqual(to_float(" 16.75"), 16.75)
        self.assertEqual(to_float("1.234,50"), 1234.5)
        self.assertIsNone(to_float(None))

    def test_parse_size(self):
        self.assertEqual(parse_size("Burger de vacuno 6 unidades Selección de Dia 540 g"), (0.54, "kg"))
        self.assertEqual(parse_size("Agua mineral 1,5 l"), (1.5, "l"))
        self.assertEqual(parse_size("Lata 33 cl"), (0.33, "l"))


class Mercadona(unittest.TestCase):
    def test_normalize(self):
        cat = json.loads((FIX / "mercadona_category.json").read_text(encoding="utf-8"))
        prods = [mercadona.normalize(p, "Aceite, especias y salsas", "Aceite de oliva")
                 for sub in cat["categories"] for p in sub["products"]]
        self.assertEqual(len(prods), 2)
        bottle, can = prods
        self.assertEqual(bottle.price, 4.0)
        self.assertEqual(bottle.brand, "Hacendado")
        self.assertEqual(bottle.reference_unit, "l")
        self.assertEqual(can.price, 16.25)
        self.assertEqual(can.price_per_unit, 3.25)
        self.assertEqual(can.size, 5.0)
        self.assertIsNone(can.previous_price)  # tenía previous_unit_price pero no está rebajado


class Dia(unittest.TestCase):
    def test_cards(self):
        soup = BeautifulSoup((FIX / "dia_category.html").read_text(encoding="utf-8"), "html.parser")
        prods = dia.from_cards(soup, "Hamburguesas")
        self.assertEqual(len(prods), 2)
        p = prods[0]
        self.assertEqual(p.store_product_id, "244789")
        self.assertEqual(p.price, 4.29)
        self.assertEqual(p.price_per_unit, 7.94)
        self.assertEqual(p.reference_unit, "kg")
        self.assertEqual(p.brand, "Dia")
        self.assertEqual(p.size, 0.54)
        self.assertEqual(prods[1].previous_price, 2.49)


if __name__ == "__main__":
    unittest.main()
