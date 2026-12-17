"""Descarga JSON de las APIs públicas de las cadenas con peticiones normales.

Si una web responde con un bloqueo o un desafío anti-robots (HTTP 202, 403 o 429), lo
respetamos: no se intenta saltar la protección, se deja de pedir a esa web en esta ejecución
y la cadena se queda con los datos del día anterior.
"""
from __future__ import annotations

import logging

from .common import session

log = logging.getLogger("cesta.fetch")
BLOCK_CODES = (202, 403, 429)


class JSONFetcher:
    """get(url) -> dict | None. Tras un bloqueo, blocked = True y no se hacen más peticiones."""

    def __init__(self, home: str):
        self.home = home
        self.s = session()
        self.s.headers["Accept"] = "application/json"
        self.blocked = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.s.close()

    def get(self, url: str):
        if self.blocked:
            return None
        try:
            r = self.s.get(url, timeout=30)
        except Exception as e:  # noqa: BLE001
            log.warning("%s: %s", url, e)
            return None
        if r.status_code in BLOCK_CODES:
            log.error("%s responde HTTP %s (protección anti-robots). No se intenta saltar: se detiene esta cadena.",
                      self.home, r.status_code)
            self.blocked = True
            return None
        if r.status_code != 200:
            log.warning("%s -> HTTP %s", url, r.status_code)
            return None
        try:
            return r.json()
        except ValueError:
            log.error("%s no devuelve JSON (posible página de bloqueo). Se detiene esta cadena.", url)
            self.blocked = True
            return None
