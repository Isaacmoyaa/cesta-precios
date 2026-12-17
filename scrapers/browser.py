"""Descarga JSON de una web, con navegador real si hace falta.

Algunas cadenas (Dia) protegen su API con Akamai: una petición directa recibe 403. En ese
caso abrimos la web con Camoufox (Firefox preparado para no parecer un robot), dejamos que
valide la sesión y hacemos las peticiones a la API desde la propia página, con sus cookies.
"""
from __future__ import annotations

import json
import logging
import time

from .common import session

log = logging.getLogger("cesta.browser")

_FETCH_JS = """
async (url) => {
  const r = await fetch(url, {headers: {Accept: 'application/json'}, credentials: 'include'});
  return {status: r.status, body: await r.text()};
}
"""


class JSONFetcher:
    """get(url) -> dict | None. Prueba con requests; si la web lo bloquea, cambia al navegador."""

    def __init__(self, home: str, force_browser: bool = False):
        self.home = home
        self.s = session()
        self.s.headers["Accept"] = "application/json"
        self.use_browser = force_browser
        self._cm = self._browser = self.page = None

    def __enter__(self):
        if self.use_browser:
            self._open_browser()
        return self

    def __exit__(self, *exc):
        if self._cm:
            self._cm.__exit__(*exc)

    def _open_browser(self):
        if self.page:
            return
        from camoufox.sync_api import Camoufox  # import tardío: solo se instala en Actions

        log.info("Abriendo navegador para %s", self.home)
        self._cm = Camoufox(headless=True, geoip=True)
        self._browser = self._cm.__enter__()
        self.page = self._browser.new_page()
        self.page.goto(self.home, wait_until="domcontentloaded", timeout=90_000)
        time.sleep(4)
        for sel in ("#onetrust-reject-all-handler", "#onetrust-accept-btn-handler"):
            try:
                self.page.click(sel, timeout=3_000)
                break
            except Exception:  # noqa: BLE001
                pass
        self.page.mouse.move(400, 300)
        time.sleep(2)
        self.use_browser = True

    def get(self, url: str):
        if not self.use_browser:
            try:
                r = self.s.get(url, timeout=30)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (403, 429):
                    log.warning("%s -> HTTP %s; paso a navegador", url, r.status_code)
                    self._open_browser()
                else:
                    log.warning("%s -> HTTP %s", url, r.status_code)
                    return None
            except ValueError:
                log.warning("%s no devolvió JSON; paso a navegador", url)
                self._open_browser()
            except Exception as e:  # noqa: BLE001
                log.warning("%s: %s", url, e)
                return None
        for attempt in range(2):
            try:
                resp = self.page.evaluate(_FETCH_JS, url)
            except Exception as e:  # noqa: BLE001
                log.warning("navegador %s: %s", url, e)
                time.sleep(3)
                continue
            if resp["status"] == 200:
                try:
                    return json.loads(resp["body"])
                except ValueError:
                    log.warning("%s: respuesta no JSON (página de bloqueo)", url)
            else:
                log.warning("%s -> HTTP %s (navegador)", url, resp["status"])
            if attempt == 0:  # renovar la sesión y reintentar una vez
                self.page.goto(self.home, wait_until="domcontentloaded", timeout=90_000)
                time.sleep(5)
        return None
