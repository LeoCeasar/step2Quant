from __future__ import annotations

import random

from playwright.sync_api import Browser, Playwright, sync_playwright

from .client import UA_POOL


class BrowserFetcher:
    """Lazy Playwright singleton. Construction is cheap; chromium starts on first get()."""

    def __init__(self) -> None:
        self._p: Playwright | None = None
        self._browser: Browser | None = None

    def _ensure_started(self) -> None:
        if self._browser is not None:
            return
        self._p = sync_playwright().start()
        self._browser = self._p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )

    def get(self, url: str, wait_for: str | None = None, timeout_ms: int = 45000) -> str:
        self._ensure_started()
        assert self._browser is not None
        ctx = self._browser.new_context(
            user_agent=random.choice(UA_POOL),
            locale="en-US",
            timezone_id="America/New_York",
            viewport={"width": 1440, "height": 900},
        )
        try:
            page = ctx.new_page()
            try:
                # Minimal anti-detection — hide webdriver flag
                page.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                )
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                if wait_for:
                    page.wait_for_selector(wait_for, timeout=15000)
                return page.content()
            finally:
                page.close()
        finally:
            ctx.close()

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._p is not None:
            self._p.stop()
            self._p = None
