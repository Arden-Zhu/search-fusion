"""Paging test for DuckDuckGo, Bing and Yahoo with Playwright.

The engines take turns, so each one gets at most one page every 15 seconds or so. An engine stops
at 50 unique organic URLs, when there is no next page, after two pages with nothing new, at a
challenge page, or after MAX_PAGES.
"""

import json
import random
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus, urljoin

import serp_parse
from bs4 import BeautifulSoup
from playwright.sync_api import Error, sync_playwright
from serp_probe import ENGINES, TERM, find_block

OUT = Path("output/pages")
WANTED = 50
MAX_PAGES = 12
NEXT_LINK = {"bing": "a.sb_pagN[href]", "yahoo": "a.next[href]"}


class Engine:
    def __init__(self, name, browser):
        self.name, self.n, self.idle, self.done = name, 0, 0, None
        self.seen, self.log = set(), []
        self.page = browser.new_context(
            viewport={"width": 1366, "height": 900}, locale="en-US", color_scheme="light"
        ).new_page()
        self.next_url = ENGINES[name].format(q=quote_plus(TERM))
        self.status = None
        self.page.on("response", self.remember_status)

    def remember_status(self, response):
        if response.request.is_navigation_request():
            self.status = response.status

    def goto(self):
        """One retry for a server error. A refusal is never retried."""
        try:
            return self.page.goto(self.next_url, wait_until="domcontentloaded", timeout=45000)
        except Error:
            if self.status in (403, 429, 999):
                raise
            print(f"{self.name}: error with status {self.status}, one retry in 20 s", flush=True)
            time.sleep(20)
            return self.page.goto(self.next_url, wait_until="domcontentloaded", timeout=45000)

    def load(self):
        """Show the next page of results. Returns the HTTP status."""
        if self.name == "duckduckgo" and self.n:  # one page that grows
            button = self.page.locator("#more-results")
            if not button.count():
                return None
            button.scroll_into_view_if_needed()
            button.click()
            self.page.wait_for_timeout(4000)
            return 200
        if self.name == "yahoo" and self.n:  # its page 2 answers 500 unless reached by its link
            link = self.page.locator(NEXT_LINK["yahoo"]).first
            link.evaluate("a => a.removeAttribute('target')")
            with self.page.expect_navigation(wait_until="domcontentloaded", timeout=45000) as nav:
                link.click()
            self.page.wait_for_timeout(5000)
            return nav.value.status if nav.value else 0
        resp = self.goto()
        self.page.wait_for_timeout(5000)
        return resp.status if resp else 0

    def step(self):
        status = self.load()
        if status is None:
            self.done = "no more results"
            return
        block = find_block(self.page.url, status, self.page.inner_text("body"))
        if block:
            self.done = f"blocked: {block}"
            return
        self.n += 1
        html = self.page.content()
        stem = OUT / f"{self.name}{1 if self.name == 'duckduckgo' else self.n}"
        stem.with_suffix(".html").write_text(html, encoding="utf-8")
        self.page.screenshot(path=stem.with_suffix(".png"), full_page=True)
        rows = list(getattr(serp_parse, self.name)(BeautifulSoup(html, "lxml")))
        organic = [serp_parse.canonical(r["url"]) for r in rows if not r["is_ad"]]
        new = set(organic) - self.seen
        self.seen |= new
        self.idle = 0 if new else self.idle + 1
        self.log.append({"page": self.n, "rows": len(rows), "new": len(new)})
        print(f"{self.name} page {self.n}: new {len(new)}, total {len(self.seen)}", flush=True)
        if len(self.seen) >= WANTED:
            self.done = "reached 50"
        elif self.idle == 2:
            self.done = "two pages with nothing new"
        elif self.n == MAX_PAGES:
            self.done = "page limit"
        elif self.name in NEXT_LINK:
            link = self.page.locator(NEXT_LINK[self.name]).first
            if link.count():
                self.next_url = urljoin(self.page.url, link.get_attribute("href"))
            else:
                self.done = "no next page"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False)
        names = sys.argv[1:] or ["duckduckgo", "bing", "yahoo"]
        engines = [Engine(n, browser) for n in names]
        while any(not e.done for e in engines):
            start = time.time()
            for e in engines:
                if not e.done:
                    try:
                        e.step()
                    except Exception as err:
                        e.done = f"error: {type(err).__name__}: {str(err)[:120]}"
            time.sleep(max(0, random.uniform(12, 20) - (time.time() - start)))
        browser.close()
    path = OUT / "report.json"
    report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for e in engines:
        report[e.name] = {"total": len(e.seen), "stopped": e.done, "pages": e.log}
    path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    for name, r in report.items():
        print(name, r["total"], "|", r["stopped"])


if __name__ == "__main__":
    main()
