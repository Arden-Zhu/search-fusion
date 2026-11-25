"""Small test: open one results page per search engine and save its HTML and screenshot.

One page per engine, with a pause in between. The browser is not disguised and nothing on the
page is clicked. A challenge or consent page is saved and reported, never worked around.
Parsing happens offline in serp_parse.py, so it can be repeated without new requests.
"""

import json
import random
import time
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

TERM = "Childhood cancer early diagnosis methods"
OUT = Path("output/serp_probe")
ENGINES = {
    "duckduckgo": "https://duckduckgo.com/?q={q}&kl=us-en",
    "bing": "https://www.bing.com/search?q={q}&cc=us",
    "yahoo": "https://search.yahoo.com/search?p={q}",
    "google": "https://www.google.com/search?q={q}&hl=en&gl=us",
}
# Text that only appears on challenge or consent pages
BLOCK_MARKERS = [
    "unusual traffic",
    "bots use duckduckgo too",
    "verify you are human",
    "one last step",
    "please solve the challenge",
    "before you continue",
]


def find_block(url, status, text):
    if "/sorry/" in url or "consent." in url:
        return f"redirected to {url[:80]}"
    if status in (202, 403, 429, 503):
        return f"HTTP {status}"
    low = text.lower()
    return next((m for m in BLOCK_MARKERS if m in low), None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False)
        try:
            for i, (engine, template) in enumerate(ENGINES.items()):
                if i:
                    time.sleep(random.uniform(10, 20))
                row = {"engine": engine, "term": TERM}
                context = browser.new_context(
                    viewport={"width": 1366, "height": 900},
                    locale="en-US",
                    color_scheme="light",
                )
                page = context.new_page()
                try:
                    resp = page.goto(
                        template.format(q=quote_plus(TERM)),
                        wait_until="domcontentloaded",
                        timeout=45000,
                    )
                    page.wait_for_timeout(6000)  # results are rendered by JavaScript
                    html = page.content()
                    text = page.inner_text("body")
                    (OUT / f"{engine}.html").write_text(html, encoding="utf-8")
                    page.screenshot(path=OUT / f"{engine}.png", full_page=True)
                    status = resp.status if resp else None
                    row.update(
                        status=status,
                        final_url=page.url,
                        title=page.title(),
                        html_kb=len(html) // 1024,
                        block=find_block(page.url, status, text),
                    )
                except Exception as e:
                    row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
                finally:
                    context.close()
                report.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
        finally:
            browser.close()
    (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
