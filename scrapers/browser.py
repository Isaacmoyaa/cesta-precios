"""Descarga JSON de las APIs públicas de las cadenas con peticiones normales.

Antes de nada se lee el robots.txt de la web y solo se piden las rutas que permite.
Si una web responde con un bloqueo o un desafío anti-robots (HTTP 202, 403 o 429), lo
respetamos: no se intenta saltar la protección, se deja de pedir a esa web en esta ejecución
y la cadena se queda con los datos del día anterior.
"""
from __future__ import annotations

import logging
from urllib import robotparser
from urllib.parse import urlsplit

from .common import USER_AGENT, session

log = logging.getLogger("cesta.fetch")
BLOCK_CODES = (202, 403, 429)


class JSONFetcher:
    """get(url) -> dict | None. Tras un bloqueo, blocked = True y no se hacen más peticiones."""

    def __init__(self, home: str):
        self.home = home
        self.s = session()
        self.s.headers["Accept"] = "application/json"
        self.blocked = False
        self.robots = robotparser.RobotFileParser()
        try:  # se respeta el robots.txt de cada web: si una ruta no está permitida, no se pide
            r = self.s.get(f"{urlsplit(home).scheme}://{urlsplit(home).netloc}/robots.txt", timeout=20)
            self.robots.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:  # noqa: BLE001
            self.robots.parse([])

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.s.close()

    def get_text(self, url: str) -> str | None:
        """Como get(), pero devuelve el HTML/XML en texto (mismas reglas de robots.txt y bloqueos)."""
        if self.blocked:
            return None
        if not self.robots.can_fetch(USER_AGENT, url):
            log.error("%s no está permitido por el robots.txt de la web. Se detiene esta cadena.", url)
            self.blocked = True
            return None
        try:
            r = self.s.get(url, timeout=30, headers={"Accept": "text/html,application/xml;q=0.9,*/*;q=0.8"})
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
        r.encoding = r.encoding if "charset" in r.headers.get("Content-Type", "").lower() else "utf-8"
        return r.text

    def get(self, url: str):
        if self.blocked:
            return None
        if not self.robots.can_fetch(USER_AGENT, url):
            log.error("%s no está permitido por el robots.txt de la web. Se detiene esta cadena.", url)
            self.blocked = True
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
        if r.status_code not in (200, 206):  # 206: lista por partes (VTEX)
            log.warning("%s -> HTTP %s", url, r.status_code)
            return None
        try:
            return r.json()
        except ValueError:
            log.error("%s no devuelve JSON (posible página de bloqueo). Se detiene esta cadena.", url)
            self.blocked = True
            return None
