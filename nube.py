"""Base de datos en la nube (Supabase): baja las correcciones hechas a mano y sube los precios leídos hoy.

Va después de leer los precios y antes de preparar los datos de la web. Es un extra: sin clave no hace nada, y si la
base no contesta, avisa y la web se publica igual, con la última copia de las correcciones (data/correcciones.json).

Necesita dos variables: SUPABASE_URL (la dirección del proyecto, que no es secreta) y SUPABASE_SECRET (la clave
secreta, que solo está en los secretos de GitHub). Las tablas están en supabase/migrations.

La primera vez que sube una cadena, sube también los días anteriores guardados en data/history.

Uso: python nube.py
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

import ofertas
from build_web_data import STORES

DATA = Path(__file__).parent / "data"
LOTE = 1000      # productos por envío


class Nube:
    """La API de Supabase, con la clave secreta. La clave no se escribe nunca en los registros."""

    def __init__(self, url: str, clave: str):
        self.url = url.rstrip("/") + "/rest/v1/"
        self.s = requests.Session()
        self.s.headers["apikey"] = clave
        if clave.startswith("eyJ"):                    # claves antiguas; las nuevas (sb_secret_...) van solo en «apikey»
            self.s.headers["Authorization"] = f"Bearer {clave}"

    def _pide(self, metodo: str, que: str, **k):
        r = self.s.request(metodo, self.url + que, timeout=60, **k)
        if not r.ok:
            raise RuntimeError(f"{que}: HTTP {r.status_code} {r.text[:300]}")
        return r.json() if r.content else None

    def llama(self, funcion: str, **datos):
        return self._pide("POST", "rpc/" + funcion, json=datos)

    def hay(self, tabla: str, **filtros) -> bool:
        return bool(self._pide("GET", tabla, params={**filtros, "limit": 1}))

    def lee(self, tabla: str, **filtros) -> list[dict]:
        filas: list[dict] = []
        while True:
            tanda = self._pide("GET", tabla, params={**filtros, "limit": LOTE, "offset": len(filas)})
            filas += tanda
            if len(tanda) < LOTE:
                return filas

    def pon(self, tabla: str, filas: list[dict]):
        self._pide("POST", tabla, json=filas, headers={"Prefer": "resolution=merge-duplicates,return=minimal"})


def precio_y_oferta(r: dict) -> dict | None:
    """Lo mismo que enseña la web: lo que paga cualquiera por una unidad y, aparte, las condiciones de la oferta."""
    if not r.get("price") or r["price"] < 0.005:
        return None
    precio, antes, oferta = ofertas.preparar(r)
    return {"precio": round(precio, 2), "antes": round(antes, 2) if antes else None, "oferta": oferta}


def filas_de_hoy(productos: list[dict]) -> dict[str, dict]:
    out = {}
    for r in productos:
        if p := precio_y_oferta(r):
            i = str(r["store_product_id"])
            out[i] = {"id": i, "nombre": r["name"], "marca": r.get("brand") or None, "ean": r.get("ean") or None, "seccion": r.get("category") or None,
                      "cantidad": r.get("size"), "unidad": r.get("size_unit"), **p}
    return out


def filas_de_antes(archivo: Path, cadena: str, hoy: dict[str, dict]) -> dict[str, dict]:
    """Los precios de un día guardado, solo de los productos que siguen a la venta."""
    num = lambda x: float(x) if x else None
    out = {}
    with gzip.open(archivo, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            i = r["store_product_id"]
            if i in hoy and (p := precio_y_oferta({"store": cadena, "price": num(r["price"]), "previous_price": num(r.get("previous_price")), "promo": r.get("promo") or None})):
                out[i] = {**hoy[i], **p}
    return out


def guarda(nube: Nube, cadena: str, dia: str, filas: dict[str, dict]) -> int:
    """Sube un día por tandas. Devuelve cuántos precios han cambiado."""
    v = list(filas.values())
    return sum(nube.llama("guardar_precios", p_cadena=cadena, p_dia=dia, p_filas=v[i:i + LOTE])["precios"] for i in range(0, len(v), LOTE))


def baja_correcciones(nube: Nube, data: Path = DATA):
    hoy = datetime.now(ZoneInfo("Europe/Madrid")).date().isoformat()
    filas = nube.lee("correcciones", select="cadena,producto,cambio,hasta", order="cadena,producto", **{"or": f"(hasta.is.null,hasta.gte.{hoy})"})
    (data / "correcciones.json").write_text(json.dumps(filas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(filas)} correcciones en vigor")


def sube_precios(nube: Nube, data: Path = DATA):
    nube.pon("cadenas", [{"id": i, "nombre": n} for i, n in STORES])
    for cadena, _ in STORES:
        f = data / "latest" / f"{cadena}.json"
        if not f.exists():
            continue
        productos = json.loads(f.read_text(encoding="utf-8"))
        hoy = filas_de_hoy(productos)
        if not hoy:
            continue
        dia = max(r["scraped_at"][:10] for r in productos)
        if not nube.hay("precios", select="desde", cadena=f"eq.{cadena}", desde=f"lt.{dia}"):
            for d in sorted((data / "history").glob("*")):
                antes = d / f"{cadena}.csv.gz"
                if d.name < dia and antes.exists():
                    guarda(nube, cadena, d.name, filas_de_antes(antes, cadena, hoy))
        cambios = guarda(nube, cadena, dia, hoy)
        bajas = nube.llama("marcar_bajas", p_cadena=cadena, p_dia=dia, p_ids=list(hoy))
        print(f"{cadena}: {len(hoy)} productos del {dia}, {cambios} precios nuevos o cambiados, {bajas} que ya no están")


def main() -> int:
    url, clave = os.environ.get("SUPABASE_URL", "").strip(), os.environ.get("SUPABASE_SECRET", "").strip()
    if not (url and clave):
        print("La base de datos en la nube no está activada: no hay nada que hacer")
        return 0
    nube, fallos = Nube(url, clave), 0
    for paso in (baja_correcciones, sube_precios):
        try:
            paso(nube)
        except (requests.RequestException, RuntimeError) as e:
            fallos += 1
            print(f"::warning::Base de datos en la nube: {e}")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
