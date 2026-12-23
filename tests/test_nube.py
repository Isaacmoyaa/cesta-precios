"""La base de datos en la nube: qué se sube, qué correcciones se aplican y quién puede entrar.

Las tablas y los permisos se prueban en un PostgreSQL de verdad, creado para la ocasión, si está instalado en el ordenador
(en GitHub no se hace: ahí basta con probar el código). El servidor de prueba hace de API de Supabase, solo con lo que usa nube.py.
"""
import contextlib
import gzip
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import build_web_data
import nube

RAIZ = Path(__file__).parent.parent
BIN = next((d for d in sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True) if (d / "initdb").exists()), None)
SECRETA, PUBLICA = "sb_secret_de_prueba", "sb_publishable_de_prueba"
ANA, LUIS = "00000000-0000-0000-0000-00000000000a", "00000000-0000-0000-0000-00000000000b"
# lo que Supabase ya trae puesto, con los permisos más abiertos que puede traer
COMO_SUPABASE = f"""
create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
create schema auth; grant usage on schema auth, public to anon, authenticated, service_role;
create table auth.users (id uuid primary key, email text);
create function auth.uid() returns uuid language sql stable as $$ select (nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')::uuid $$;
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant execute on functions to anon, authenticated, service_role;
insert into auth.users values ('{ANA}', 'ana@example.com'), ('{LUIS}', 'luis@example.com');
"""
FUNCIONES = {"guardar_precios": "p_cadena text, p_dia date, p_filas jsonb", "marcar_bajas": "p_cadena text, p_dia date, p_ids text[]"}


def producto(i, precio, **k):
    return {"store": "condis", "store_product_id": i, "name": f"Producto {i}", "price": precio, "size": 1, "size_unit": "l", "scraped_at": "2026-12-23T03:20:00+00:00", **k}


class Codigo(unittest.TestCase):
    def test_se_guarda_lo_que_paga_cualquiera(self):
        socio = producto("1", 3.99, store="lidl", previous_price=5.75, promo="Con la app Lidl Plus (gratis)")
        self.assertEqual(nube.precio_y_oferta(socio), {"precio": 5.75, "antes": None, "oferta": {"t": "cada", "n": 1, "p": 3.99, "club": "Lidl Plus"}})
        self.assertEqual(nube.precio_y_oferta(producto("2", 1.0, previous_price=1.2)), {"precio": 1.0, "antes": 1.2, "oferta": None})
        self.assertIsNone(nube.precio_y_oferta(producto("3", 0)))

    def test_sin_clave_no_hace_nada(self):
        entorno = {k: os.environ.pop(k) for k in ("SUPABASE_URL", "SUPABASE_SECRET") if k in os.environ}
        self.addCleanup(os.environ.update, entorno)
        with contextlib.redirect_stdout(io.StringIO()) as s:
            self.assertEqual(nube.main(), 0)
        self.assertIn("no está activada", s.getvalue())

    def test_correcciones(self):
        r = {**producto("1", 1.0, promo="3x2", previous_price=2.0), "price_per_unit": 1.0, "reference_unit": "l"}
        ver = lambda **c: build_web_data.corregir([dict(r)], {"1": c})
        self.assertEqual(ver(ocultar=True), [])
        self.assertEqual((x := ver(precio=1.5, cantidad=0.5)[0])["price_per_unit"], 3.0)
        self.assertEqual((x["price"], x["promo"]), (1.5, "3x2"))                          # lo que no se corrige se queda
        self.assertEqual([ver(sin_oferta=True)[0][k] for k in ("promo", "previous_price", "price")], [None, None, 1.0])
        self.assertEqual(ver(nombre="Leche", no_es=["leche-entera"])[0]["no_es"], ["leche-entera"])
        self.assertEqual(build_web_data.corregir([dict(r)], {"2": {"ocultar": True}}), [r])

    def test_correcciones_caducadas(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "correcciones.json"
            self.assertEqual(build_web_data.arreglos_en_vigor(f, "2026-12-23"), {})
            f.write_text(json.dumps([{"cadena": "aldi", "producto": "1", "cambio": {"precio": 1}, "hasta": "2026-12-22"}, {"cadena": "aldi", "producto": 2, "cambio": {"precio": 2}, "hasta": None}]))
            self.assertEqual(build_web_data.arreglos_en_vigor(f, "2026-12-23"), {"aldi": {"2": {"precio": 2}}})


@unittest.skipIf(BIN is None or os.environ.get("GITHUB_ACTIONS"), "hace falta PostgreSQL y solo se prueba al cambiar la base de datos")
class BaseDeDatos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.dir.chmod(0o777)
        cls.como = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []
        cls.pg = cls.dir / "pg"
        subprocess.run([*cls.como, BIN / "initdb", "-D", cls.pg, "-U", "postgres", "-A", "trust", "-E", "UTF8", "--no-sync"], check=True, capture_output=True, cwd=cls.dir)
        subprocess.run([*cls.como, BIN / "pg_ctl", "-D", cls.pg, "-w", "-l", cls.dir / "log", "-o", f"-c listen_addresses='' -k {cls.dir}", "start"], check=True, capture_output=True, cwd=cls.dir)
        cls.sql(COMO_SUPABASE)
        for f in sorted((RAIZ / "supabase" / "migrations").glob("*.sql")):
            cls.sql(f.read_text(encoding="utf-8"))
        cls.sql(f"insert into public.admins values ('{ANA}')")
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), type("Api", (Api,), {"sql": cls.sql, "log_message": lambda *a: None}))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.nube = nube.Nube(f"http://127.0.0.1:{cls.srv.server_port}", SECRETA)
        cls.nube.s.trust_env = False

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        subprocess.run([*cls.como, BIN / "pg_ctl", "-D", cls.pg, "-m", "immediate", "stop"], capture_output=True, cwd=cls.dir)
        shutil.rmtree(cls.dir, ignore_errors=True)

    @classmethod
    def sql(cls, texto, papel=None, usuario=None):
        antes = (f"set role {papel};" if papel else "") + (f"set request.jwt.claims = '{json.dumps({'sub': usuario})}';" if usuario else "")
        r = subprocess.run([BIN / "psql", "-h", cls.dir, "-U", "postgres", "-qAtX", "-v", "ON_ERROR_STOP=1"], input=antes + texto, text=True, capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.strip())
        return r.stdout.strip()

    def setUp(self):
        self.sql("truncate public.precios, public.productos, public.correcciones, public.cadenas; insert into public.cadenas values ('condis', 'Condis'), ('aldi', 'Aldi')")

    def dia(self, dia, *productos):
        return nube.guarda(self.nube, "condis", dia, nube.filas_de_hoy(list(productos)))

    def precios(self, i="1"):
        return self.sql(f"select desde, precio, coalesce(antes::text, '-'), coalesce(oferta ->> 't', '-') from public.precios where producto = '{i}' order by desde").splitlines()

    def test_solo_se_guardan_los_cambios(self):
        p = lambda precio, **k: producto("1", precio, **k)
        self.assertEqual(self.dia("2026-12-20", p(1.0), producto("2", 2.0, size_unit="m")), 2)
        self.assertEqual(self.dia("2026-12-21", p(1.0)), 0)
        self.assertEqual(self.dia("2026-12-22", p(0.9, previous_price=1.0)), 1)
        self.assertEqual(self.dia("2026-12-23", p(0.9, previous_price=1.0, promo="3x2")), 1)         # también cuenta si cambia la oferta
        self.assertEqual(self.precios(), ["2026-12-20|1.00|-|-", "2026-12-22|0.90|1.00|-", "2026-12-23|0.90|1.00|nxm"])
        self.assertEqual(self.dia("2026-12-23", p(0.9, previous_price=1.0, promo="3x2")), 0)         # repetir el día no duplica nada
        self.assertEqual(self.dia("2026-12-23", p(0.9, previous_price=1.0)), 0)                      # segunda lectura: hoy sigue como ayer
        self.assertEqual(len(self.precios()), 2)
        self.assertEqual(self.dia("2026-12-24", p(0.95)), 1)
        self.assertEqual(self.dia("2026-12-24", p(0.96)), 1)                                         # y si se corrige el mismo día, vale lo último
        self.assertEqual(self.precios()[-1], "2026-12-24|0.96|-|-")

    def test_bajas_y_regresos(self):
        self.dia("2026-12-20", producto("1", 1.0), producto("2", 2.0))
        self.assertEqual(self.nube.llama("marcar_bajas", p_cadena="condis", p_dia="2026-12-21", p_ids=["1"]), 1)
        self.assertEqual(self.sql("select id, alta, baja from public.productos order by id"), "1|2026-12-20|\n2|2026-12-20|2026-12-21")
        self.dia("2026-12-22", producto("2", 2.0))
        self.assertEqual(self.sql("select baja is null from public.productos where id = '2'"), "t")
        with self.assertRaises(RuntimeError):                                                        # una lista vacía no puede borrar una cadena
            self.nube.llama("marcar_bajas", p_cadena="condis", p_dia="2026-12-23", p_ids=[])

    def test_la_primera_noche_sube_tambien_los_dias_guardados(self):
        data = self.dir / "data"
        shutil.rmtree(data, ignore_errors=True)
        (data / "latest").mkdir(parents=True)
        (data / "latest" / "condis.json").write_text(json.dumps([producto("1", 1.5), producto("2", 2.0)]), encoding="utf-8")
        for d, precio in (("2026-12-21", "1.0"), ("2026-12-22", "1.0"), ("2026-12-23", "1.5")):
            (data / "history" / d).mkdir(parents=True)
            with gzip.open(data / "history" / d / "condis.csv.gz", "wt", encoding="utf-8") as f:
                f.write(f"store_product_id,name,price,previous_price,promo\n1,Producto 1,{precio},,\nviejo,Ya no existe,9.0,,\n")
        for _ in range(2):                                                                           # la segunda vez no cambia nada
            with contextlib.redirect_stdout(io.StringIO()) as s:
                nube.sube_precios(self.nube, data)
            self.assertEqual(self.precios(), ["2026-12-21|1.00|-|-", "2026-12-23|1.50|-|-"])
        self.assertIn("condis: 2 productos del 2026-12-23, 0 precios nuevos o cambiados, 0 que ya no están", s.getvalue())
        self.assertEqual(self.sql("select count(*) from public.productos"), "2")
        self.assertEqual(self.sql("select count(*) from public.cadenas"), str(len(nube.STORES)))

    def test_correcciones_de_ida_y_vuelta(self):
        self.sql("insert into public.correcciones (cadena, producto, cambio, motivo) values ('condis', '1', '{\"precio\": 1.25}', 'nota privada')", "authenticated", ANA)
        self.sql("insert into public.correcciones (cadena, producto, cambio, hasta) values ('condis', '2', '{\"ocultar\": true}', '2020-01-01')", "authenticated", ANA)
        with contextlib.redirect_stdout(io.StringIO()):
            nube.baja_correcciones(self.nube, self.dir)
        texto = (self.dir / "correcciones.json").read_text(encoding="utf-8")
        self.assertNotIn("privada", texto)                                                           # las notas no salen: el archivo es público
        self.assertEqual(build_web_data.arreglos_en_vigor(self.dir / "correcciones.json", "2026-12-23"), {"condis": {"1": {"precio": 1.25}}})
        for malo in ("[]", "{}", '{"preico": 1}'):
            with self.assertRaises(RuntimeError, msg=malo):
                self.sql(f"insert into public.correcciones (cadena, producto, cambio) values ('condis', '9', '{malo}')", "authenticated", ANA)

    def test_quien_puede_entrar(self):
        self.dia("2026-12-20", producto("1", 1.0))
        self.sql("insert into public.correcciones (cadena, producto, cambio) values ('condis', '1', '{\"ocultar\": true}')", "authenticated", ANA)
        for tabla in ("admins", "cadenas", "productos", "precios", "correcciones"):
            with self.assertRaises(RuntimeError, msg=tabla):                                         # sin cuenta no se ve nada
                self.sql(f"select * from public.{tabla}", "anon")
        for tabla in ("cadenas", "productos", "precios", "correcciones"):
            self.assertEqual(self.sql(f"select count(*) from public.{tabla}", "authenticated", LUIS), "0", tabla)      # con una cuenta normal, tampoco
            self.assertNotEqual(self.sql(f"select count(*) from public.{tabla}", "authenticated", ANA), "0", tabla)
        prohibido = ["insert into public.correcciones (cadena, producto, cambio) values ('condis', '2', '{\"ocultar\": true}')",
                     f"insert into public.admins values ('{LUIS}')", "select * from public.admins", "update public.precios set precio = 0.01", "delete from public.productos",
                     "select public.guardar_precios('condis', '2026-12-21', '[]')", "select public.marcar_bajas('condis', '2026-12-21', array['x'])"]
        for papel, usuario in (("anon", None), ("authenticated", LUIS)):
            for orden in prohibido:
                with self.assertRaises(RuntimeError, msg=(papel, orden)):
                    self.sql(orden, papel, usuario)
        self.assertEqual(self.sql("with x as (delete from public.correcciones returning 1) select count(*) from x", "authenticated", LUIS), "0")
        with self.assertRaises(RuntimeError):                                                        # la administradora corrige, pero los precios los pone la lectura
            self.sql("update public.precios set precio = 0.01", "authenticated", ANA)

    def test_con_la_clave_publica_no_se_puede_subir(self):
        otra = nube.Nube(self.nube.url.removesuffix("/rest/v1/"), PUBLICA)
        otra.s.trust_env = False
        with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
            nube.guarda(otra, "condis", "2026-12-20", nube.filas_de_hoy([producto("1", 1.0)]))


class Api(BaseHTTPRequestHandler):
    """Las cuatro cosas de la API de Supabase que usa nube.py, contestadas por el PostgreSQL de prueba."""

    def _contesta(self, orden):
        papel = {SECRETA: "service_role", PUBLICA: "anon"}.get(self.headers.get("apikey"))
        try:
            codigo, cuerpo = 200, self.sql(orden, papel) or "null"
        except RuntimeError as e:
            codigo, cuerpo = 401 if "permission denied" in str(e) else 400, json.dumps({"message": str(e)})
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(cuerpo.encode())

    def do_GET(self):
        u = urlsplit(self.path)
        tabla, q = u.path.removeprefix("/rest/v1/"), {k: v[0] for k, v in parse_qs(u.query).items()}
        donde = [f"({c} is null or {c} >= '{v}')" for c, v in ([("hasta", q["or"].rsplit(".", 1)[1].rstrip(")"))] if "or" in q else [])]
        donde += [f"{c} {({'eq': '=', 'lt': '<'})[v.split('.', 1)[0]]} '{v.split('.', 1)[1]}'" for c, v in q.items() if v.startswith(("eq.", "lt."))]
        self._contesta(f"select coalesce(json_agg(x), '[]') from (select {q['select']} from public.{tabla} where {' and '.join(donde) or 'true'}"
                       f"{' order by ' + q['order'] if 'order' in q else ''} limit {q['limit']} offset {q.get('offset', 0)}) x")

    def do_POST(self):
        que = urlsplit(self.path).path.removeprefix("/rest/v1/")
        cuerpo = "$cuerpo$" + self.rfile.read(int(self.headers["Content-Length"])).decode() + "$cuerpo$"
        if que == "cadenas" and "merge-duplicates" in self.headers["Prefer"]:
            return self._contesta(f"insert into public.cadenas select * from jsonb_populate_recordset(null::public.cadenas, {cuerpo}) on conflict (id) do update set nombre = excluded.nombre")
        f = que.removeprefix("rpc/")
        self._contesta(f"select to_json(public.{f}({', '.join(a.split()[0] for a in FUNCIONES[f].split(', '))})) from jsonb_to_record({cuerpo}) as x ({FUNCIONES[f]})")


if __name__ == "__main__":
    unittest.main()
