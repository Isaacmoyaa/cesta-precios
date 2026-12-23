"""La web de verdad, en un navegador: que se pueda usar de principio a fin y que las cuentas cuadren con lo que se ve.

Necesita los datos ya preparados (python build_web_data.py) y Chrome. Se ejecuta antes de publicar: si algo falla, la web no se publica.
"""
import json
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).parent.parent / "web"
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

LISTA = "2 leche entera, 12 huevos, 2 barras de pan, arroz, tomate frito, atún en aceite, pechuga de pollo, patatas, 2 coca cola, papel higiénico"
SUMAS = """() => {
  const num = e => { const c = e.cloneNode(true); c.querySelectorAll('s,em').forEach(x => x.remove()); return Math.round(+c.textContent.replace(/[^0-9,]/g, '').replace(',', '.') * 100); };
  const sum = q => [...document.querySelectorAll(q)].reduce((t, e) => t + num(e), 0);
  return {elegido: num(document.querySelector('.way[aria-pressed=true] .wp b')), cabeceras: sum('.shop header b'), lineas: sum('.ln .p'), productos: document.querySelectorAll('.ln').length};
}"""


class Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@unittest.skipUnless(sync_playwright and (WEB / "data" / "catalog.json").exists(), "faltan los datos de la web o el navegador")
class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quieto, directory=str(WEB)))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}/"
        cls.pw = sync_playwright().start()
        cls.b = cls.pw.chromium.launch(channel="chrome")
        cat = json.loads((WEB / "data" / "catalog.json").read_text(encoding="utf-8"))
        cls.stores = [s for s, m in sorted(cat["meta"]["stores"].items(), key=lambda x: -x[1]["n"]) if m["n"]][:3]

    @classmethod
    def tearDownClass(cls):
        cls.b.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def abrir(self, ancho=390, **estado):
        cx = self.b.new_context(viewport={"width": ancho, "height": 844}, locale="es-ES", timezone_id="Europe/Madrid")
        self.addCleanup(cx.close)
        pg = cx.new_page()
        self.fallos = []
        pg.on("pageerror", lambda e: self.fallos.append(str(e)))
        pg.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort())   # sin fotos ni nada de fuera
        if estado:
            pg.add_init_script(f"if (!sessionStorage.i) {{ sessionStorage.i = 1; localStorage.setItem('cesta-web-v1', {json.dumps(json.dumps(estado))}); }}")
        pg.goto(self.url)
        pg.wait_for_function("document.querySelector('#load').hidden")
        return pg

    def con_lista(self, ancho=390, **estado):
        pg = self.abrir(ancho, stores=self.stores, **estado)
        pg.fill("#add", LISTA)
        pg.click("#addform button")
        return pg

    def test_primera_vez(self):
        pg = self.abrir()
        self.assertTrue(pg.is_visible("#v-supers"))                       # empieza por elegir los súpers
        for s in self.stores:
            pg.check(f"[data-store={s}]")
        pg.click("#go-lista")
        pg.fill("#add", LISTA)
        pg.click("#addform button")
        self.assertIn("10 productos", pg.inner_text("#lh"))
        self.assertTrue(pg.is_visible("#lbar"))
        self.assertEqual(self.fallos, [])

    def test_las_cuentas_cuadran(self):
        pg = self.con_lista()
        pg.click("#t-comprar")
        for pri in ("ahorro", "equilibrio", "comodidad"):
            for tope in ("1", "2", "3", "0"):
                if not pg.evaluate("document.querySelector('#tune').open"):
                    pg.click("#tune summary")
                pg.click(f"#tune [data-pref=pri][data-val={pri}]")
                pg.click(f"#tune [data-pref=max][data-val='{tope}']")
                r = pg.evaluate(SUMAS)
                self.assertEqual((r["cabeceras"], r["lineas"]), (r["elegido"], r["elegido"]), (pri, tope, r))   # lo que se ve suma lo que se dice
                if tope != "0":
                    self.assertLessEqual(pg.locator(".shop").count(), int(tope))
        for i in range(pg.locator(".ways > .way").count()):               # y también al elegir cualquier otra manera
            pg.locator(".ways > .way").nth(i).click()
            r = pg.evaluate(SUMAS)
            self.assertEqual((r["cabeceras"], r["lineas"]), (r["elegido"], r["elegido"]), r)
        pg.click("#how summary")
        self.assertIn("De cuándo son los precios", pg.inner_text("#how"))
        self.assertEqual(self.fallos, [])

    def test_la_lista_de_antes_se_conserva(self):
        pg = self.abrir(stores=self.stores, list={"g:leche-entera": 2, "g:huevos": 1, "t:coca cola": 1}, fav=[], opt=3, done={"g:huevos": 1})
        self.assertIn("3 productos", pg.inner_text("#lh"))
        self.assertEqual(self.fallos, [])

    def test_varias_listas(self):
        pg = self.con_lista()
        pg.click("#lsbtn")
        pg.fill("#lsname", "Semanal")
        pg.select_option("#lsevery", "7")
        pg.click("#lsnew")
        pg.fill("#lsname", "Fiesta")
        pg.click("#lsok")
        self.assertIn("Fiesta", pg.inner_text("#lh"))
        pg.fill("#add", "cerveza")
        pg.click("#addform button")
        pg.click("#lsbtn")
        pg.click(".lsr >> nth=0")
        pg.click("#lsok")
        self.assertIn("Semanal", pg.inner_text("#lh"))
        self.assertIn("10 productos", pg.inner_text("#lh"))
        pg.reload()
        pg.wait_for_function("document.querySelector('#load').hidden")
        self.assertIn("Mis listas (2)", pg.inner_text("#lsbtn"))
        pg.click("#t-ofertas")
        pg.click("#menu summary")
        pg.click("#m-lists")
        pg.click("#lsok")
        pg.wait_for_selector("#v-lista:not([hidden])", timeout=5000)      # «Listo» lleva a la lista
        self.assertEqual(self.fallos, [])

    def test_buscar_mira_todos_los_supers(self):
        pg = self.abrir(stores=self.stores)
        pg.goto(self.url + "#buscar")
        pg.fill("#q", "leche")
        pg.wait_for_selector(".n-res")
        self.assertGreaterEqual(len(set(pg.locator("#results .r .sb").all_inner_texts())), 2)
        pg.click("[data-cmp] >> nth=0")
        self.assertTrue(pg.is_visible(".cmp"))
        self.assertEqual(self.fallos, [])

    def test_opinion(self):
        pg = self.con_lista()
        correo = pg.evaluate("window.CESTA_CONFIG.feedbackEndpoint ? '' : window.CESTA_CONFIG.owner.email")
        if not correo:
            self.skipTest("las opiniones no van por correo")
        pg.click("footer [data-open-fb]")
        self.assertIn(correo, pg.inner_text("#fb"))                       # si el correo no se abre, se ve adónde escribir
        self.assertFalse(pg.is_visible("#fbmail"))
        pg.fill("#fbtext", "Me gusta")
        pg.click("#fbsend")
        self.assertIn("envía el mensaje", pg.inner_text("#toast"))
        pg.click("footer [data-open-fb]")
        self.assertEqual(pg.input_value("#fbtext"), "Me gusta")           # lo escrito no se pierde
        self.assertEqual(self.fallos, [])

    def test_cabe_en_un_movil_estrecho(self):
        pg = self.con_lista(320)
        for v in ("supers", "lista", "comprar", "ofertas", "buscar", "armario", "ajustes"):
            pg.goto(self.url + "#" + v)
            pg.wait_for_selector(f"#v-{v}:not([hidden])")
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, v)
        self.assertEqual(self.fallos, [])


if __name__ == "__main__":
    unittest.main()
