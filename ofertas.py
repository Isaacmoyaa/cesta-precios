"""Ofertas: convierte el texto de cada cadena ("2ªu 50%", "Llévate 3 y paga 2", "2x6,50€") en condiciones con las que se puede echar la cuenta.

La web no interpreta textos: recibe estas condiciones y `calc` (web/motor.js) calcula lo que se paga de verdad.

    {"t": "nxm", "n": 3, "m": 2}       te llevas 3 y pagas 2
    {"t": "seg", "d": 0.7}             2ª unidad con un 70 % de descuento
    {"t": "lote", "n": 2, "p": 6.5}    2 por 6,50 €
    {"t": "cada", "n": 3, "p": 0.89}   desde 3 unidades, a 0,89 € cada una (n = 1: desde la primera)
    {"t": "pct", "d": 0.2}             20 % menos al pagar
    {"t": "info", "x": "..."}          se enseña, pero no entra en la cuenta (se acumula en la tarjeta, no dice cuántas hay que llevarse...)

"club": solo para quien tiene esa tarjeta o app; al resto se le cobra el precio normal.
"x":    lo que decía la cadena, cuando no basta con lo anterior.
"""
from __future__ import annotations

import re
from collections import Counter

CLUBS = {"lidl": "Lidl Plus", "ametller": "Club Ametller Origen", "dia": "Club Dia", "caprabo": "tarjeta Caprabo", "consum": "tarjeta Mundo Consum"}

EUR = r"(\d+(?:[.,]\d{1,2})?)\s*€"
# avisos de la tienda online que no son ofertas
NO_ES_OFERTA = re.compile(r"\bprime\b|antelaci|env[ií]o|exclusiva web|novedad|^nuevo$|agotad|impuesto", re.I)
ACUMULA = re.compile(r"acumul|cheque|saldo|se devuelve", re.I)
CON_CLUB = re.compile(r"\bclub\b|\bapp\b|con (?:la |tu )?tarjeta|socio", re.I)
LOTE = re.compile(rf"(?<![\d.,])(\d{{1,2}})\s*(?:x|(?:uds?\.?|unidades|u\.?)?\s*por)\s*{EUR}", re.I)
NXM = re.compile(r"(?<![\d.,])(\d{1,2})\s*x\s*(\d{1,2})(?![\d.,]|\s*(?:€|g\b|gr\b|kg|ml|cl|l\b|ud|u\b))", re.I)
LLEVA = re.compile(r"(?:ll[eé]va(?:te)?|emporta(?:'?t)?(?:'n)?|compra)\s*(\d{1,2})\s*(?:y|i|,)?\s*(?:paga(?:'n|s)?|solo pagas)\s*(\d{1,2})\b(?!\s*€)", re.I)
UD2 = r"(?:\b2\s*[ªa]?\s*(?:ud|unidad|unitat|u)\b\.?|\bsegunda\s+unidad|\bsegona(?:\s+unitat)?)"
SEGUNDA = re.compile(UD2 + r"\D{0,12}(\d{1,3})\s*%", re.I)
SEGUNDA_GRATIS = re.compile(UD2 + r"\s+(?:gratis|de regal)", re.I)
DTO_N = re.compile(rf"{EUR}\s*(?:de descuento\s*)?(?:comprando|llevando|por)\s*(\d{{1,2}})\b", re.I)
DESDE_N = re.compile(rf"(?:a partir de|desde|comprando|llevando)\s*(\d{{1,2}})\b\D{{0,25}}{EUR}", re.I)
VARIAS = re.compile(rf"varias\D{{0,5}}{EUR}\s*cada", re.I)
PRECIO = re.compile(EUR)
PCT = re.compile(r"(\d{1,2})\s*%")


def num(s: str) -> float:
    return float(s.replace(",", "."))


def leer(texto: str | None, precio: float, antes: float | None = None, cadena: str = "", folleto: bool = False) -> dict | None:
    """Condiciones de la oferta, o None si el texto no dice nada que haya que enseñar. `precio` es el de una unidad."""
    x = re.sub(r"\s+", " ", texto or "").strip()
    if not x or NO_ES_OFERTA.search(x):
        return None
    if ACUMULA.search(x):                                            # lo que se acumula en la tarjeta no baja el ticket de hoy
        return {"t": "info", "x": x, "club": CLUBS.get(cadena, "tarjeta de la tienda")}
    socio = {"club": CLUBS.get(cadena, "tarjeta de la tienda")} if CON_CLUB.search(x) else {}
    if (m := LOTE.search(x)) and int(m[1]) > 1:                      # "2x4€" de algo que ya vale 1,99 € no es una oferta
        return {"t": "lote", "n": int(m[1]), "p": num(m[2]), **socio} if num(m[2]) < int(m[1]) * precio - 0.004 else None
    if (m := LLEVA.search(x) or NXM.search(x)) and int(m[1]) > int(m[2]) > 0:
        return {"t": "nxm", "n": int(m[1]), "m": int(m[2]), **socio}
    if SEGUNDA_GRATIS.search(x):
        return {"t": "nxm", "n": 2, "m": 1, **socio}
    if (m := SEGUNDA.search(x)) and 0 < int(m[1]) <= 100:
        return {"t": "seg", "d": int(m[1]) / 100, **socio}
    if (m := DTO_N.search(x)) and int(m[2]) > 1 and num(m[1]) < int(m[2]) * precio:
        return {"t": "lote", "n": int(m[2]), "p": round(int(m[2]) * precio - num(m[1]), 2), **socio}
    if (m := DESDE_N.search(x)) and num(m[2]) < precio:
        return {"t": "cada", "n": int(m[1]), "p": num(m[2]), **socio}
    if m := VARIAS.search(x):                                        # Plusfresc: a veces no dice cuántas hay que llevarse
        n = re.search(r"\((?=[^)]*?(\d{1,2})\s*(?:unitats|unidades|uds?|u)\b)", x[m.end():], re.I)
        if n and int(n[1]) > 1 and num(m[1]) < precio:
            return {"t": "cada", "n": int(n[1]), "p": num(m[1]), **socio}
        return {"t": "info", "x": f"Llevando varias, {m[1].replace('.', ',')} € cada una", **socio}
    if socio and (m := PRECIO.search(x)) and num(m[1]) < precio:     # "Club Dia: 1,99 €"
        return {"t": "cada", "n": 1, "p": num(m[1]), **socio}
    if antes and antes > precio:                                     # la rebaja ya está en el precio que enseña la tienda
        return None if not socio else {"t": "info", "x": x, **socio}
    if folleto and (m := PCT.search(x)):                             # en los folletos apuntamos el precio de antes del descuento
        return {"t": "pct", "d": int(m[1]) / 100, **socio}
    return {"t": "info", "x": x, **socio}


def preparar(r: dict) -> tuple[float, float | None, dict | None]:
    """(precio que paga cualquiera por una unidad, precio de antes, oferta) de un producto leído."""
    precio, antes, texto, cadena = r["price"], r.get("previous_price"), r.get("promo"), r["store"]
    antes = antes if antes and antes > precio else None
    if antes and texto and CON_CLUB.search(texto) and not ACUMULA.search(texto) and not PRECIO.search(texto):
        # Lidl enseña el precio con la app y tacha el normal: la cuenta empieza por el normal
        return antes, None, {"t": "cada", "n": 1, "p": precio, "club": CLUBS.get(cadena, "tarjeta de la tienda")}
    return precio, antes, leer(texto, precio, antes, cadena, bool(r.get("flyer")))


CONOCIDAS = ("Llevando varias", "Bajada de precio", "Precio rebajado", "Ha bajado de precio", "Oferta de la semana")


def raras(rows: list[dict]) -> list[tuple[str, int]]:
    """Textos que no se saben contar, si son muchos: puede que una cadena haya cambiado su forma de escribir las ofertas."""
    con = [r for r in rows if r.get("oferta")]
    c = Counter(f"{r['store']}: {r['oferta']['x']}" for r in con if r["oferta"]["t"] == "info" and not r["oferta"].get("club") and not r["oferta"]["x"].startswith(CONOCIDAS))
    return c.most_common(5) if sum(c.values()) > max(20, 0.03 * len(con)) else []
