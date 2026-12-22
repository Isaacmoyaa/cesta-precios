"""Navegador normal (Chrome sin ventana) para las webs que pintan los productos con JavaScript.

No es un navegador camuflado: se presenta con nuestro nombre y correo (USER_AGENT), lee antes el
robots.txt, va despacio, no descarga fotos ni vídeos y, si la web responde con un bloqueo o un desafío
anti-robots (HTTP 202, 403, 429 o una página de comprobación), se para y no insiste.
"""
from __future__ import annotations

import logging
import os
import re
import time

from .browser import BLOCK_CODES, JSONFetcher
from .common import USER_AGENT

log = logging.getLogger("cesta.render")
CHALLENGE = re.compile(r"just a moment|attention required|access denied|verify you are human|comprobando.*navegador|captcha", re.I)


class Renderer(JSONFetcher):
    """with Renderer(home) as r: r.open(url) -> r.load_all(...) -> r.html().  Hereda get() y get_text() (peticiones normales)."""

    def __init__(self, home: str, minutes: float = 25):
        super().__init__(home)
        self.deadline = time.monotonic() + minutes * 60
        self.captured: list[tuple[str, object]] = []   # respuestas JSON que pide la propia página
        self._seen_api: set[str] = set()
        self._pw = self._browser = self.page = None

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        args = {"headless": True}
        if os.environ.get("CHROME_PATH"):
            args["executable_path"] = os.environ["CHROME_PATH"]
        try:
            self._browser = self._pw.chromium.launch(**args) if "executable_path" in args else self._pw.chromium.launch(channel="chrome", **args)
        except Exception:  # noqa: BLE001  (sin Chrome instalado: el Chromium de Playwright)
            self._browser = self._pw.chromium.launch(headless=True)
        ctx = self._browser.new_context(user_agent=USER_AGENT, locale="es-ES", viewport={"width": 1366, "height": 900})
        ctx.route("**/*", lambda route: route.abort() if route.request.resource_type in ("image", "media", "font") else route.continue_())
        self.page = ctx.new_page()
        self.page.on("response", self._on_response)
        return self

    def __exit__(self, *exc):
        for x in (self._browser, self._pw):
            try:
                x.close() if x is self._browser else x.stop()
            except Exception:  # noqa: BLE001
                pass
        super().__exit__(*exc)

    def _on_response(self, resp):
        if resp.request.resource_type not in ("xhr", "fetch"):
            return
        base = f"{resp.request.method} {resp.url.split('?')[0]}"
        if "json" in (resp.headers.get("content-type") or ""):
            try:
                self.captured.append((resp.url, resp.json()))
            except Exception:  # noqa: BLE001
                return
            if base not in self._seen_api and len(self._seen_api) < 25:  # diagnóstico: qué datos pide su web
                self._seen_api.add(base)
                log.info("la página pide JSON a %s", base)

    @property
    def out_of_time(self) -> bool:
        return time.monotonic() > self.deadline

    def open(self, url: str, ready: str | None = None, timeout: float = 15) -> bool:
        """Abre una página. `ready` es una expresión JavaScript que indica que ya hay productos."""
        if self.blocked or self.out_of_time:
            return False
        if not self.robots.can_fetch(USER_AGENT, url):
            log.warning("%s no está permitido por el robots.txt: se omite.", url)
            return False
        self.captured.clear()
        try:
            r = self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:  # noqa: BLE001
            log.warning("%s: %s", url, str(e).splitlines()[0])
            return False
        status = r.status if r else 0
        if status in BLOCK_CODES or CHALLENGE.search(self.page.title() or ""):
            log.error("%s responde HTTP %s o pide una comprobación anti-robots. No se intenta saltar: se detiene esta cadena.", self.home, status)
            self.blocked = True
            return False
        if status >= 400:
            log.warning("%s -> HTTP %s", url, status)
            return False
        if ready:
            try:
                self.page.wait_for_function(ready, timeout=timeout * 1000)
            except Exception:  # noqa: BLE001
                return False
        return True

    def load_all(self, count: str, rounds: int = 80, pause: float = 1.0, patience: int = 3) -> int:
        """Baja por la página hasta que dejan de aparecer productos. `count` es JavaScript que los cuenta."""
        n, idle = self.page.evaluate(count), 0
        for _ in range(rounds):
            if self.out_of_time or idle >= patience:
                break
            self.page.evaluate("window.scrollTo(0, document.body.scrollHeight); document.querySelectorAll('*').forEach(e => { if (e.scrollHeight > e.clientHeight + 400 && /auto|scroll/.test(getComputedStyle(e).overflowY)) e.scrollTop = e.scrollHeight; })")
            time.sleep(pause)
            m = self.page.evaluate(count)
            if m <= n:  # un pequeño vaivén: algunas webs solo cargan al cruzar el final
                idle += 1
                self.page.mouse.wheel(0, -900)
                time.sleep(0.25)
                self.page.mouse.wheel(0, 4000)
            else:
                idle = 0
            n = max(n, m)
        return n

    def html(self) -> str:
        return self.page.content()
