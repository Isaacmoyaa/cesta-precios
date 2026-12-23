"""El diccionario de productos genéricos: que "leche entera" sea leche entera y no leche en polvo."""
import re
import unittest
from pathlib import Path

import build_web_data as B
import genericos

#  cadena | nombre | cantidad | unidad | categoría | genérico esperado ("—" = ninguno de los que se comprueban)
CASOS = """
mercadona | Leche entera Hacendado | 1 | l | Leche y bebidas vegetales | leche-entera
mercadona | Leche entera sin lactosa Hacendado | 1 | l | Leche y bebidas vegetales | leche-sin-lactosa
mercadona | Leche en polvo desnatada Hacendado | 0.4 | kg | Leche y bebidas vegetales | —
mercadona | Leche corporal Deliplus | 0.4 | l | Cuidado corporal | crema-corporal
carrefour | Leche semidesnatada Carrefour Classic pack de 6 briks de 1 l | 6 | l | Lácteos | leche-semidesnatada
mercadona | Huevos grandes L | 12 | ud | Huevos | huevos
mercadona | Huevos de codorniz | 12 | ud | Huevos | —
mercadona | Aguacate | 0.2 | kg | Fruta | aguacates
condis | Agua condis mineral 8 l | 8 | l | Aguas y gaseosas | agua-mineral
mercadona | Agua micelar Deliplus | 0.4 | l | Cuidado facial | —
condis | Fanta naranja 2 l pack 2 unidades | 4 | l | Refrescos | refresco-de-naranja
condis | Tomate frito condis brik 400 g | 0.4 | kg | Conservas vegetales | tomate-frito
mercadona | Tomate pera | 1 | kg | Verdura | tomates
condis | Panceta de cerdo adobada | 0.4 | kg | Carnes | —
mercadona | Barra de pan | 0.25 | kg | Pan de horno | barra-de-pan
mercadona | Arroz redondo Hacendado | 1 | kg | Arroz | arroz
mercadona | Arroz tres delicias Hacendado ultracongelado | 1 | kg | Arroz y pasta | arroz-tres-delicias
carrefour | Champiñón entero Carrefour 300 g | 0.3 | kg | Verduras y hortalizas | champinones
condis | Champiñones enteros lata 355 g | 0.355 | kg | Conservas vegetales | champinones-en-lata
plusfresc | Llet sencera LLET NOSTRA ampolla 1,5 l | 1.5 | l | Làctics | leche-entera
plusfresc | Pit de pollastre filetejat | 1 | kg | Carn | pechuga-de-pollo
plusfresc | Oli d'oliva verge extra BORGES 1 l | 1 | l | Oli | aceite-de-oliva-virgen-extra
plusfresc | Paper higiènic PLUSFRESC 12 rotlles | 12 | ud | Drogueria | papel-higienico
lasirena | Guisantes finos 1 kg | 1 | kg | Verdura | guisantes-congelados
aldi | Tubos de goma fresa Sweet Land | 0.175 | kg | Golosinas y caramelos | —
condis | Entrecot pavo ajillo 550g aprox. | 0.55 | kg | Carnes | —
aldi | Girasoli con parmigiano reggiano y trufa negra | 0.25 | kg | Pasta fresca | —
bonarea | Finish sal | 4 | kg | Limpieza | —
bonarea | Gelatina fresa Royal | 0.17 | kg | Postres | —
condis | Té rojo hornimans con ciruela y anís 20 unidades | 20 | ud | Infusiones | —
plusfresc | Tomata fregida Alteza, 350 g | 0.35 | kg | Alimentació Tomata Fregida i Sofregits | tomate-frito
plusfresc | Blat de moro dolç Alteza, pot 285 grams | 0.285 | kg | Alimentació Conserves Vegetals | maiz-dulce
plusfresc | Pebre negre mòlt Alteza, 45 g | 0.045 | kg | Alimentació Espècies | pimienta-negra
plusfresc | Oli de gira-sol 0,2 graus Alteza, 1 l | 1 | l | Alimentació Olis | aceite-de-girasol
plusfresc | Mongeta verda fina tallada Alteza, 360 g | 0.36 | kg | Alimentació Conserves Vegetals | —
plusfresc | Espinacs tallats Alteza, 400 g | 0.4 | kg | Congelats Paqueteria | espinacas-congeladas
plusfresc | Xoriç pamplona extra fi Alteza, 2 unitats 180 g | 0.18 | kg | Frescos Envasats | chorizo
ametller | Pechuga de pollo fileteado Ametller Origen | 1 | kg | Carne y charcutería | pechuga-de-pollo
""".strip().splitlines()


def fila(store, name, size, unit, cat, price=1.0, **k):
    return {"store": store, "name": name, "price": price, "size": size, "size_unit": unit, "category": cat, **k}


def clasifica(rows):
    gens, _ = genericos.clasificar(rows, [""] * len(rows), B.plain, B.strip_brand, B.CA_ES, B.CATALAN)
    de = {i: {} for i in range(len(rows))}
    for g in gens:
        for i, medida, granel in g["p"]:
            de[i][g["id"]] = (medida, granel)
    return de


class Genericos(unittest.TestCase):
    def test_cada_producto_en_su_generico(self):
        casos = [[x.strip() for x in c.split("|")] for c in CASOS]
        de = clasifica([fila(s, n, float(z), u, c) for s, n, z, u, c, _ in casos])
        for i, c in enumerate(casos):
            with self.subTest(c[1]):
                self.assertEqual(list(de[i]) or ["—"], [c[5]])

    def test_cantidades(self):
        de = clasifica([
            fila("mercadona", "Café en cápsula extra fuerte Hacendado", 0.104, "kg", "Café", 3.8, price_per_unit=0.19, reference_unit="ud"),
            fila("mercadona", "Detergente ropa Ariel Pods en cápsulas", 0.46, "kg", "Detergente y suavizante ropa", 6.9, price_per_unit=0.36, reference_unit="ud"),
            fila("caprabo", "Gambón 20-30 piezas", 1, "kg", ""), fila("carrefour", "Manzana golden granel 1 kg aprox", 1, "kg", "Frutas"),
            fila("condis", "Zanahoria condis bolsa 1 kg", 1, "kg", "Verduras y hortalizas"), fila("mercadona", "Papel higiénico doble hoja Bosque Verde", 1, "ud", "Papel higiénico", 2.45, price_per_unit=0.204, reference_unit="ud"),
            fila("caprabo", "Pechugas de pollo enteras, formato ahorro XXL", 1, "kg", "", 6.2)])
        self.assertEqual(de[0]["cafe-en-capsulas"], (20.0, False))
        self.assertEqual(de[1]["detergente-para-lavadora"], (19.0, False))
        self.assertEqual(de[2]["gambas-o-langostinos"], (1.0, True))   # a precio por kilo: se paga lo que se pesa
        self.assertEqual(de[3]["manzanas"], (1.0, True))
        self.assertEqual(de[4]["zanahorias"], (1.0, False))            # una bolsa es una bolsa
        self.assertEqual(de[5]["papel-higienico"], (12.0, False))
        self.assertEqual(de[6]["pechuga-de-pollo"], (1.0, False))      # por kilo, pero no venden 500 g de un formato XXL
        de = clasifica([fila("lasirena", "Rodaja de salmón", 1, "kg", "Pescado", 21.99, packaging="granel"), fila("ametller", "Nuggets de pollo para Airfryer", 1, "kg", "Carne", 14.5, packaging="granel")])
        self.assertEqual(de[0]["salmon"], (1.0, True))
        self.assertEqual(de[1], {})                                    # al peso y sin saber cuánto te llevas: no se puede comparar con un paquete

    def test_dibujos_que_se_ven_en_todas_partes(self):
        """Windows 10 no sabe pintar los emojis de 2020 en adelante (aceituna, judías, cepillo de dientes…): salen como un cuadradito."""
        nuevos = re.compile("[\U0001FA74-\U0001FA77\U0001FA7B-\U0001FA7F\U0001FA83-\U0001FA8F\U0001FA96-\U0001FAFF\U0001F6D6-\U0001F6D7\U0001F6DC-\U0001F6DF\U0001F6FB\U0001F6FC"
                            "\U0001F7F0\U0001F90C\U0001F972\U0001F977-\U0001F979\U0001F9A3\U0001F9A4\U0001F9AB-\U0001F9AD\U0001F9CB\U0001F9CC]")
        raiz = Path(__file__).parent.parent
        for f in ("genericos.py", "web/app.js", "web/motor.js", "web/index.html"):
            self.assertEqual(nuevos.findall((raiz / f).read_text(encoding="utf-8")), [], f)

    def test_tabla(self):
        gens = genericos.cargar(B.plain)
        self.assertGreater(len(gens), 400)
        for g in gens:
            self.assertTrue(g["inc"], g["name"])
            self.assertGreater(g["q"], 0, g["name"])

    def test_cadena_mal_leida(self):
        """El 23-dic el lector de Ametller guardó el precio por kilo como precio del envase: no debe llegar a la web."""
        nombres = [("Arroz redondo", 1.0, "kg", "Arroz", 1.2), ("Macarrones", 0.5, "kg", "Pasta", 0.9), ("Azúcar blanco", 1.0, "kg", "Azúcar", 1.1), ("Leche entera", 1.0, "l", "Leche", 1.0),
                   ("Mayonesa", 0.45, "kg", "Salsas", 1.3), ("Tomate frito", 0.4, "kg", "Conservas", 0.9), ("Queso rallado", 0.2, "kg", "Quesos", 1.6), ("Café molido natural", 0.25, "kg", "Café", 2.6)]
        rows = [fila(s, n, z, u, c, p / z if s == "ametller" else p) for s in ("mercadona", "condis", "aldi", "ametller") for n, z, u, c, p in nombres]
        gens, _ = genericos.clasificar(rows, [""] * len(rows), B.plain, B.strip_brand, B.CA_ES, B.CATALAN)
        self.assertEqual(list(genericos.cadenas_raras(gens, rows, 5)), ["ametller"])

    def test_formato_para_la_web(self):
        rows = [fila("mercadona", "Leche entera Hacendado", 1, "l", "Leche"), fila("caprabo", "Gambón 20-30 piezas", 1, "kg", "")]
        gens, _ = genericos.clasificar(rows, ["", ""], B.plain, B.strip_brand, B.CA_ES, B.CATALAN)
        web, grupos = genericos.para_web(gens, rows)
        g = {x["i"]: x for x in web}
        self.assertEqual((g["leche-entera"]["p"], g["leche-entera"]["q"], g["leche-entera"]["u"]), ([0], 1.0, "l"))
        self.assertEqual((g["gambas-o-langostinos"]["p"], g["gambas-o-langostinos"]["w"]), ([1], [0]))
        self.assertIn("coca cola", g["refresco-de-cola"]["b"])          # las marcas van aparte
        self.assertNotIn("coca cola", g["refresco-de-cola"]["s"])
        self.assertEqual(len(grupos), 18)


if __name__ == "__main__":
    unittest.main()
