import json
import unittest
from pathlib import Path

from scrapers import bonpreu, carrefour, condis, dia, mercadona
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
    def test_search_items(self):
        data = json.loads((FIX / "dia_search.json").read_text(encoding="utf-8"))
        club, pack = [dia.normalize(it) for it in data["search_items"]]
        self.assertEqual(club.price, 1.29)              # precio normal, no el de socio
        self.assertIn("Club Dia", club.promo)
        self.assertEqual(club.reference_unit, "l")
        self.assertEqual(pack.size, 6.0)
        self.assertEqual(pack.promo, "2ª UD AL 50%")
        self.assertTrue(pack.url.startswith("https://www.dia.es/"))


class Bonpreu(unittest.TestCase):
    def test_page(self):
        data = json.loads((FIX / "bonpreu_page.json").read_text(encoding="utf-8"))
        (p,) = [bonpreu.normalize(d, None) for g in data["productGroups"] for d in g["decoratedProducts"]]
        self.assertEqual((p.store_product_id, p.price, p.price_per_unit, p.reference_unit), ("23882", 4.98, 0.83, "l"))
        self.assertEqual((p.size, p.size_unit, p.brand), (6.0, "l", "Bonpreu"))
        self.assertEqual(p.category, "Làctics i ous")


class Carrefour(unittest.TestCase):
    def test_plp(self):
        data = json.loads((FIX / "carrefour_plp.json").read_text(encoding="utf-8"))
        melon, cola = [carrefour.normalize(it, "Frutas") for it in data["results"]["items"]]
        self.assertEqual((melon.price, melon.previous_price, melon.price_per_unit, melon.reference_unit), (5.67, 6.45, 1.89, "kg"))
        self.assertEqual((melon.promo, melon.brand, melon.store_product_id), ("Super Precio", "Carrefour", "prod231537"))
        self.assertIsNone(cola.previous_price)  # tachado igual al precio: no es rebaja
        self.assertEqual(cola.promo, "3x2")

    def test_leaf_categories(self):
        xml = "".join(f"<url><loc>https://www.carrefour.es{u}</loc></url>" for u in [
            "/supermercado/frescos/frutas/cat220006/c", "/supermercado/frescos/frutas/sandias-y-melones/cat370013/c",
            "/supermercado/frescos/frutas/uvas/cat220013/c", "/supermercado/bebidas/cat20003/c"])
        self.assertEqual(carrefour.leaf_categories(xml), [
            "/supermercado/bebidas/cat20003/c", "/supermercado/frescos/frutas/sandias-y-melones/cat370013/c",
            "/supermercado/frescos/frutas/uvas/cat220013/c"])


class Condis(unittest.TestCase):
    def test_cards(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup((FIX / "condis_category.html").read_text(encoding="utf-8"), "html.parser")
        q, paleta, cerveza = condis.from_cards(soup, "Ofertas")
        self.assertEqual((q.store_product_id, q.price, q.previous_price, q.price_per_unit, q.reference_unit),
                         ("123456", 1.94, 1.95, 7.76, "kg"))
        self.assertEqual(q.promo, "Segunda Unidad 50%")
        self.assertEqual(q.name, "Quinoa sos 250 g")
        self.assertEqual(paleta.promo, "2ªu 70%")
        self.assertEqual((cerveza.price, cerveza.reference_unit, cerveza.size), (1.89, "l", 0.5))


if __name__ == "__main__":
    unittest.main()
