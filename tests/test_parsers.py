import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import build_web_data
from scrapers import aldi, ametller, bonarea, bonpreu, carrefour, condis, dia, lidl, mercadona, plusfresc, vtex
from scrapers.common import Product, clean_previous, fix_size, parse_size, to_float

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

class Sizes(unittest.TestCase):
    def test_packs(self):
        for text, want in {
            "cerveza estrella damm 25 cl 12 unidades": (3.0, "l"), "cerveza est.damm botella 20cl 6 unidades": (1.2, "l"),
            "Yogur natural 4 u. de 125 g": (0.5, "kg"), "pack de 8 x 125 g": (1.0, "kg"), "Agua 1,5 l 1 unidad": (1.5, "l"),
            "Leche fresca A2 1,5L": (1.5, "l"), "Huevos L 12 unidades": (12, "ud"), "Caldo 2 uni x 1 l": (2.0, "l"),
        }.items():
            self.assertEqual(parse_size(text), want, text)

    def test_fix_size(self):
        # precio por litro mal puesto en origen (24,92 €/l): manda el formato del nombre
        p = fix_size(Product("condis", "1", "cerveza 20cl 6 unidades", 2.99, size=1.2, size_unit="l", price_per_unit=24.92, reference_unit="l"))
        self.assertEqual((p.size, p.price_per_unit), (1.2, 2.49))
        # el nombre no dice el peso total: se deduce de precio ÷ €/l
        p = fix_size(Product("condis", "2", "batido 3 unidades", 1.99, size=3, size_unit="ud", price_per_unit=3.32, reference_unit="l"))
        self.assertEqual((p.size, p.size_unit), (0.599, "l"))


class Condis(unittest.TestCase):
    def cards(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup((FIX / "condis_category.html").read_text(encoding="utf-8"), "html.parser")
        return {p.store_product_id: p for p in condis.from_cards(soup, "Ofertas")}

    def test_cards(self):
        c = self.cards()
        q = c["123456"]
        self.assertEqual((q.name, q.price, q.previous_price, q.price_per_unit, q.reference_unit, q.promo),
                         ("Quinoa sos 250 g", 1.94, 1.95, 7.76, "kg", "Segunda Unidad 50%"))
        self.assertEqual(c["777"].promo, "2ªu 70%")
        self.assertEqual(c["616041"].image, "https://cdn.condis.es/fit-in/190x200/es/products/616041.jpg")

    def test_direct_discount(self):
        p = self.cards()["616041"]  # 14,39 € con "Dto 2.20€ en la unidad": se pagan 12,19 €
        self.assertEqual((p.price, p.previous_price, p.price_per_unit), (12.19, 15.19, 17.42))

    def test_sizes_are_not_offers(self):
        self.assertIsNone(self.cards()["222333"].promo)  # servilletas 33x33

    def test_never_takes_price_from_neighbour(self):
        c = self.cards()
        self.assertEqual((c["190001"].price, c["190001"].price_per_unit), (3.48, 6.96))  # al peso: "€/Kg"
        self.assertNotIn("190002", c)  # sin precio visible: se descarta, no hereda el del vecino


class Aldi(unittest.TestCase):
    TODAY = date(2026, 12, 22)

    def test_category(self):
        prods, links = aldi.parse_page((FIX / "aldi_category.html").read_text(encoding="utf-8"), self.TODAY)
        zero, limon, tonica, cola = prods
        self.assertEqual((zero.store_product_id, zero.price, zero.size, zero.price_per_unit), ("794400", 2.19, 2.0, 1.1))
        self.assertEqual((limon.price, limon.previous_price), (1.85, None))      # la oferta empieza el 26: aún no vale
        self.assertEqual((tonica.price, tonica.promo), (1.83, "2ª ud al -50%"))  # 0,91 es el precio de la 2ª unidad
        self.assertEqual((cola.brand, cola.price), ("River", 0.34))
        self.assertIn("/productos/bebidas/zumos.html", links)
        later = aldi.parse_page((FIX / "aldi_category.html").read_text(encoding="utf-8"), date(2026, 12, 27))[0]
        self.assertEqual((later[1].price, later[1].previous_price), (1.5, 1.85))
        self.assertIsNone(later[2].promo)  # la 2ª unidad acabó el 22

    def test_offers(self):
        o = aldi.parse_offers((FIX / "aldi_ofertas.html").read_text(encoding="utf-8"), self.TODAY)
        self.assertEqual([p.store_product_id for p in o], ["601502100", "601502200"])  # ni menaje ni lo que empieza el 26
        self.assertEqual((o[1].price, o[1].previous_price), (5.99, 7.99))


    def test_split_texts(self):
        """La web real parte los textos en trozos: "kg = " y "5.17" no son un precio de antes."""
        tile = lambda *t: "<h1>Dulces</h1><a href='/producto/x-%s.html'>" % t[0] + "<p>SWEET LAND®</p><h2>Gominolas</h2>" + "".join(f"<span>{x}</span>" for x in t[1:]) + "</a>"  # noqa: E731
        html = tile("1", "1.55", "0,3 kg unidad", "kg = ", "5.17") + tile("2", "2.99", "3.99", "0,15 kg unidad", "kg", "=", "19.93") + tile("3", "1.59", "200 ml unidad", "100-ml = ", "0.80")
        a, b, c = aldi.parse_page(html, self.TODAY)[0]
        self.assertEqual((a.price, a.previous_price, a.price_per_unit, a.reference_unit), (1.55, None, 5.17, "kg"))
        self.assertEqual((b.price, b.previous_price), (2.99, 3.99))
        self.assertEqual((c.price, c.previous_price, c.price_per_unit), (1.59, None, 8.0))


class OtherStores(unittest.TestCase):
    def test_lasirena_al_peso(self):
        """"measurementUnit": "kg": el precio es por kilo, no por pieza."""
        d = json.loads((FIX / "lasirena_search.json").read_text(encoding="utf-8"))[0]
        d["items"][0].update(measurementUnit="kg", unitMultiplier=0.25)
        p = vtex.normalize("lasirena", d)
        self.assertEqual((p.price, p.size, p.size_unit, p.price_per_unit, p.packaging), (12.99, 1.0, "kg", 12.99, "granel"))

    def test_ametller_split_texts(self):
        """Con el precio partido no se puede confundir "1,46€/L" con lo que cuesta la botella."""
        tile = lambda i, name, *t: f"<a href='/es/x/{i}.html'><img alt='{name}' src='/a.jpg'>" + "".join(f"<span>{x}</span>" for x in (name, *t)) + "</a>"  # noqa: E731
        html = (tile(1, "Leche fresca entera A2 Llet Llet 1,5L", "2,19", " €/", "u.", "Unidad: 1500 ml", "1,46€/L") + tile(2, "Olivada verde 100g", "Unidad: 100 g", "22,90€/Kg")
                + tile(3, "Huevos frescos ecológicos L - 6uds.", "3,29", " €/", "pack", "6,58€/docena") + tile(4, "Jamón de pato curado Collverd", "65,75 €/Kg") + tile(5, "Yogur natural 125g - 4uds.", "1", ",99 €/pack", "Pack: 500 g", "3,98€/Kg"))
        got = [(p.price, p.size, p.size_unit, p.price_per_unit) for p in ametller.parse_page(html)[0]]
        self.assertEqual(got, [(2.19, 1.5, "l", 1.46), (2.29, 0.1, "kg", 22.9), (3.29, 6, "ud", 0.55), (65.75, 1.0, "kg", 65.75), (1.99, 0.5, "kg", 3.98)])

    def test_ametller_club_y_al_peso(self):
        """Lo que se vio en su web el 23-dic: precio de socio primero, y fruta suelta con peso aproximado."""
        tile = lambda i, name, *t: f"<a href='/es/x/{i}.html'><img alt='{name}' src='/a.jpg'>" + "".join(f"<p>{x}</p>" for x in (name, *t)) + "</a>"  # noqa: E731
        html = (tile(1, "Refresco Green Cola 330ml", "0,65 €/u.", "0,89 €/u.", "PRECIO CLUB", "Unidad: 330 ml", "1,97€/L", "2,70€/L")
                + tile(2, "Vino Ejemplo 75cl", "5,00 €/u.", "6,00 €/u.", "Unidad: 750 ml", "6,67€/L", "8,00€/L")
                + tile(3, "Naranja postre categoria Extra", "0,81 €/u.", "*Peso unidad aprox.: 290 g", "2,79€/Kg")
                + tile(4, "Naranja - bolsa 6 kg", "5,94 €/u.", "*Peso unidad aprox.: 6000 g", "0,99€/Kg") + tile(5, "Azafrán Montsant", "3,39 €/u.", "8475€/Kg"))
        got = [(p.price, p.previous_price, p.size, p.price_per_unit, p.packaging, p.promo) for p in ametller.parse_page(html)[0]]
        self.assertEqual(got[0], (0.89, None, 0.33, 2.7, None, "0,65 € con tarjeta Club"))
        self.assertEqual(got[1], (5.0, 6.0, 0.75, 6.67, None, None))
        self.assertEqual(got[2], (2.79, None, 1.0, 2.79, "granel", None))
        self.assertEqual(got[3], (5.94, None, 6.0, 0.99, None, None))

    def test_tamanos_que_enganan(self):
        for txt, z in {"Queso el caserío lonchas 150 gr 8 unidades": (0.15, "kg"), "Detergente plus max líquido cápsulas 640g 24 unidades": (0.64, "kg"), "Refresco pepsi 1750 l": (1.75, "l"),
                       "Bolsa basura condis cubo alto 30l 20 unidades": (20, "ud"), "Pañal t-4 dodot bebe seco 9-14 kg 58 unidades": (58, "ud"), "Yogur natural 125 g 4 unidades": (0.5, "kg")}.items():
            self.assertEqual(parse_size(txt), z, txt)

    def test_precios_de_antes_falsos(self):
        mk = lambda price, prev, size: Product(store="x", store_product_id="1", name="x", price=price, size=size, size_unit="kg", previous_price=prev)  # noqa: E731
        ps = [mk(1.0, 4.0, 0.25) for _ in range(20)] + [mk(2.0, 2.5, 0.5)]
        self.assertEqual(clean_previous(ps), 20)
        self.assertEqual((ps[0].previous_price, ps[-1].previous_price), (None, 2.5))
        self.assertEqual(clean_previous([mk(4.49, 11225.0, None)]), 1)            # "Preu quilo: 11.225,00 €" del azafrán
        self.assertEqual(clean_previous([mk(2.0, 4.0, 0.5), mk(2.0, 2.5, 0.5)]), 0)  # una coincidencia suelta puede ser una rebaja real

    def test_lasirena(self):
        data = json.loads((FIX / "lasirena_search.json").read_text(encoding="utf-8"))
        bog, cro, out = [vtex.normalize("lasirena", d) for d in data]
        self.assertEqual((bog.price, bog.size, bog.price_per_unit, bog.ean, bog.previous_price), (12.99, 0.35, 37.11, "8414532014411", None))
        self.assertEqual((cro.previous_price, cro.promo), (4.99, "2ª unidad 50% croquetas"))
        self.assertIsNone(out)  # agotado

    def test_ametller(self):
        prods, more = ametller.parse_page((FIX / "ametller_category.html").read_text(encoding="utf-8"))
        pina, galletas, yogur = prods
        self.assertTrue(more)
        self.assertEqual((pina.price, pina.promo, pina.size, pina.price_per_unit), (3.79, "2x6,50€", 1.7, 2.23))
        self.assertEqual(galletas.promo, "2ªu - 30%")
        self.assertEqual((yogur.brand, yogur.price, yogur.size), ("Ametller Origen", 1.99, 0.5))

    def test_bonarea(self):
        prods, cat = bonarea.parse((FIX / "bonarea_category.html").read_text(encoding="utf-8"))
        leche, lomo, huevos, banana = prods
        self.assertEqual((cat, leche.store_product_id, leche.price, leche.size, leche.price_per_unit), ("Leche", "0003", 5.76, 6.0, 0.96))
        self.assertEqual((lomo.promo, lomo.size, lomo.packaging), ("Bajada de precio", 0.121, "peso aproximado"))
        self.assertEqual((huevos.reference_unit, huevos.size), ("ud", 12))
        self.assertEqual(banana.price, 2.04)


class Lidl(unittest.TestCase):
    def test_section(self):
        html = (FIX / "lidl_section.html").read_text(encoding="utf-8")
        self.assertEqual(lidl.sections(html), ["https://www.lidl.es/c/store/super-finde/a10089450", "https://www.lidl.es/c/frescos-carne/s10089402"])
        p = {x.store_product_id: x for x in lidl.parse(html, date(2026, 12, 22))}
        self.assertEqual((p["11150788"].price, p["11150788"].previous_price, p["11150788"].size), (2.67, 4.17, 3.0))  # 0,89 € es el precio del kilo
        self.assertEqual((p["11103828"].name, p["11103828"].promo, p["11103828"].size), ("Secreto de cerdo Butcher's", "Con la app Lidl Plus (gratis)", 0.6))
        self.assertNotIn("11138020", p)   # vale a partir del 24
        self.assertNotIn("11000002", p)   # sin precio
        self.assertEqual(p["11000003"].price, 7.99)  # solo venía como datos, sin pintar
        self.assertIn("11138020", {x.store_product_id for x in lidl.parse(html, date(2026, 12, 24))})


class Plusfresc(unittest.TestCase):
    def test_category(self):
        html = (FIX / "plusfresc_category.html").read_text(encoding="utf-8")
        self.assertEqual(plusfresc.categories(html), ["/products/110101", "/products/llet-fresca", "/products/desnatats-i-0-"])
        prods, cat = plusfresc.parse(html)
        p = {x.store_product_id: x for x in prods}
        self.assertEqual(cat, "Vi de Bodega")
        self.assertEqual((p["000359"].price, p["000359"].promo, p["000359"].size), (0.96, "2ª unidad -70%", 0.25))  # 0,62 € es la media de dos
        self.assertEqual((p["000012"].price, p["000012"].previous_price, p["000012"].promo), (12.95, 15.95, None))
        self.assertEqual((p["002399"].price, p["002399"].promo), (2.1, None))                                       # "Exclusiva WEB!" no es rebaja
        self.assertEqual((p["028475"].promo, p["028475"].price_per_unit), ("2ª unidad -50%", 1.33))
        self.assertEqual((p["030348"].size, p["030348"].size_unit), (6.0, "ud"))


class WebData(unittest.TestCase):
    """Folletos y equivalencias entre cadenas."""

    def build(self, today, rows=(), offers=()):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "latest").mkdir()
            (d / "folletos").mkdir()
            for store in {r["store"] for r in rows}:
                (d / "latest" / f"{store}.json").write_text(json.dumps([r for r in rows if r["store"] == store]), encoding="utf-8")
            (d / "folletos" / "a.json").write_text(json.dumps({"store": "caprabo", "title": "t", "from": "2026-12-17", "to": "2027-01-06",
                                                               "url": "https://x", "offers": list(offers)}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                build_web_data.build(d / "latest", d / "out.json", d / "folletos", today)
            return json.loads((d / "out.json").read_text(encoding="utf-8"))

    OFFERS = [{"name": "Cerveza 12x25 cl", "brand": "Estrella Damm", "size": 3.0, "unit": "l", "price": 6.5, "prev": 7.0},
              {"name": "Cola de rape", "brand": None, "size": 1.0, "unit": "kg", "price": 23.99, "to": "2026-12-25"},
              {"name": "Refresco de naranja o limón 2x2 l", "brand": "Fanta", "size": 4.0, "unit": "l", "price": 3.0},
              {"name": "Leche semidesnatada", "brand": "Asturiana", "size": 1.0, "unit": "l", "price": 1.0, "club": "2ª unidad -50% (se acumula en la tarjeta)"}]

    @staticmethod
    def p(store, pid, name, price, size, unit="l", **k):
        return {"store": store, "store_product_id": pid, "name": name, "price": price, "size": size, "reference_unit": unit, "size_unit": unit, **k}

    def test_offers_expire(self):
        self.assertEqual(len(self.build("2026-12-22", offers=self.OFFERS)["p"]), 4)
        c = self.build("2026-12-26", offers=self.OFFERS)
        self.assertNotIn("Cola de rape", [r[2] for r in c["p"]])         # esa oferta acababa el 25
        self.assertEqual({r[14] for r in c["p"]}, {"2027-01-06"})        # las demás llevan su último día
        self.assertEqual(self.build("2027-01-07", offers=self.OFFERS)["p"], [])
        self.assertEqual(self.build("2026-12-16", offers=self.OFFERS)["p"], [])

    def test_same_product_across_stores(self):
        rows = [self.p("mercadona", "1", "Cerveza Estrella Damm", 6.96, 3.0, brand="Estrella Damm", packaging="Pack-12"),
                self.p("mercadona", "2", "Cerveza Estrella Damm", 8.28, 3.96, brand="Estrella Damm", packaging="Pack-12"),
                self.p("mercadona", "3", "Refresco Fanta naranja", 3.4, 4.0, brand="Fanta", packaging="Pack-2"),
                self.p("condis", "4", "Cerveza estrella damm 25 cl 12 unidades", 6.99, 3.0),
                self.p("condis", "5", "Cerveza free damm sin alcohol 25 cl 12 unidades", 6.99, 3.0),
                self.p("condis", "6", "Leche asturiana semi botella 1 l", 1.12, 1.0),
                self.p("condis", "7", "Leche asturiana sin lactosa semi 1 l", 1.22, 1.0)]
        c = self.build("2026-12-22", rows, self.OFFERS)
        ids = [r[1] for r in c["p"]]
        same = {ids[int(k)]: {ids[j] for j in v} for k, v in c["same"].items()}
        beer = next(i for i in ids if "estrella-damm" in i)
        self.assertEqual(same["1"], {"4", beer})          # mismo formato: 12 x 25 cl
        self.assertNotIn("2", same)                       # 12 x 33 cl no es lo mismo
        self.assertNotIn("5", same)                       # ni la sin alcohol
        self.assertEqual({i[:9] for i in same["3"]}, {"f-refresc"})  # "naranja o limón" vale para la de naranja
        self.assertEqual({i[:7] for i in same["6"]}, {"f-leche"})    # semi = semidesnatada
        self.assertNotIn("7", same)

    def test_ofertas_listas_para_la_cuenta(self):
        f = [i for i in ("store", "id", "name", "brand", "price", "ppu", "ref", "size", "unit", "promo", "prev")]
        rows = [self.p("lidl", "1", "Fresón", 3.99, 0.5, "kg", previous_price=5.75, promo="Con la app Lidl Plus (gratis)", price_per_unit=7.98),
                self.p("condis", "2", "Atún calvo 3 latas", 3.0, 0.2, "kg", promo="2ªu 50%"), self.p("condis", "3", "Aceite condis 1 l", 3.5, 1.0, promo="No incluido en Prime")]
        c = self.build("2026-12-22", rows)
        p = {r[1]: dict(zip(f, r)) for r in c["p"]}
        self.assertEqual((p["1"]["price"], p["1"]["prev"], p["1"]["ppu"]), (5.75, None, 11.5))      # lo que paga quien no tiene la app
        self.assertEqual(p["1"]["promo"], {"t": "cada", "n": 1, "p": 3.99, "club": "Lidl Plus"})
        self.assertEqual((p["2"]["promo"], p["3"]["promo"]), ({"t": "seg", "d": 0.5}, 0))
        self.assertEqual(c["meta"]["clubs"], {"lidl": "Lidl Plus"})
        self.assertEqual((c["meta"]["stores"]["lidl"]["n"], c["meta"]["stores"]["lidl"]["offers"]), (0, 1))   # no es su surtido

    def test_precios_antiguos_no_se_publican(self):
        rows = [self.p("condis", "1", "Leche condis entera 1 l", 1.0, 1.0, scraped_at="2026-12-01T04:00:00+00:00"), self.p("aldi", "2", "Leche entera", 1.0, 1.0, brand="Milsani", scraped_at="2026-12-20T04:00:00+00:00")]
        c = self.build("2026-12-22", rows)
        self.assertEqual({r[0] for r in c["p"]}, {"aldi"})
        self.assertFalse(next(s for s in c["stores"] if s["id"] == "condis")["available"])

    def test_otro_tamano_y_marca_propia(self):
        rows = [self.p("mercadona", "1", "Aceite de oliva 0,4º Hacendado", 3.5, 1.0, brand="Hacendado"), self.p("mercadona", "2", "Aceite de oliva 0,4º Hacendado", 16.25, 5.0, brand="Hacendado"),
                self.p("mercadona", "3", "Aceite de oliva 1º Hacendado", 3.7, 5.0, brand="Hacendado"), self.p("condis", "4", "Leche condis entera 1 l", 1.0, 1.0), self.p("condis", "5", "Leche pascual entera 1 l", 1.4, 1.0)]
        c = self.build("2026-12-22", rows)
        i = {r[1]: k for k, r in enumerate(c["p"])}
        self.assertEqual({k: v for k, v in c["fmt"].items()}, {str(i["1"]): [i["2"]], str(i["2"]): [i["1"]]})   # el de 1º no es el mismo aceite
        self.assertEqual(set(c["propias"]), {i["1"], i["2"], i["3"], i["4"]})
        self.assertEqual({c["p"][i[k]][3] for k in ("4", "5")}, {"Condis", "Pascual"})                          # la marca, aunque la cadena no la dé aparte

    def test_wines_and_boxes(self):
        rows = [self.p("condis", "1", "Vino rioja viña pomal crianza 75 cl", 9.45, 0.75),
                self.p("caprabo", "2", "Vino tinto crianza DO Rioja Viña Pomal", 9.45, 0.75, brand="Viña Pomal"),
                self.p("consum", "3", "Vino tinto crianza DO Ribera del Duero Viña Pomal", 8.0, 0.75, brand="Viña Pomal"),
                self.p("condis", "4", "Vino negro perelada jardins 75 cl", 5.95, 0.75),
                self.p("consum", "5", "Vino rosado Jardins DO Catalunya Perelada", 5.95, 0.75, brand="Perelada"),
                self.p("caprabo", "6", "Vino tinto, rosado o blanco Jardins Perelada", 5.95, 0.75, brand="Perelada"),
                self.p("condis", "7", "Bombones mon cheri t30 315 g", 8.49, 0.315, "kg"),
                self.p("consum", "8", "Bombones Mon Chéri 30 uds", 8.49, 0.315, "kg", brand="Mon Chéri")]
        c = self.build("2026-12-22", rows, [])
        ids = [r[1] for r in c["p"]]
        same = {ids[int(k)]: {ids[j] for j in v} for k, v in c["same"].items()}
        self.assertEqual(same["2"], {"1"})                # "Rioja" y "DO Rioja" son el mismo vino...
        self.assertNotIn("2", same.get("3", set()))       # ...pero Ribera del Duero no
        self.assertEqual(same["6"], {"4", "5"})           # "negro" es tinto; la oferta vale también para el rosado
        self.assertNotIn("5", same["4"])
        self.assertEqual(same["7"], {"8"})                # T30 = 30 unidades

    def test_real_flyers(self):
        for f in (Path(__file__).parent.parent / "data" / "folletos").glob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            self.assertLessEqual(d["from"], d["to"], f.name)
            self.assertTrue(d["url"].startswith("https://"), f.name)
            self.assertIn(d["store"], dict(build_web_data.STORES), f.name)
            for o in d["offers"]:
                self.assertGreater(o["price"], 0, o)
                self.assertTrue(o["name"], o)
                if o.get("prev"):
                    self.assertGreater(o["prev"], o["price"], o)
                self.assertLessEqual(o.get("to") or d["to"], d["to"], o)


if __name__ == "__main__":
    unittest.main()
