"""Can a plain Playwright browser open the AI chat pages? Looks only: types and clicks nothing.

New browser, not signed in, not disguised. A challenge, consent or sign-in page is saved and
reported, never worked around. Output: output/ai_web/
"""

import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from serp_probe import find_block

OUT = Path("output/ai_web")
SITES = {
    "gemini": "https://gemini.google.com/app",
    "chatgpt": "https://chatgpt.com/",
    "copilot": "https://copilot.microsoft.com/",
}
CHALLENGE = ["just a moment", "verify you are human", "unusual activity", "security verification"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False)
        try:
            for i, (name, url) in enumerate(SITES.items()):
                if i:
                    time.sleep(8)
                row = {"site": name}
                context = browser.new_context(
                    viewport={"width": 1366, "height": 900}, locale="en-US", color_scheme="light"
                )
                page = context.new_page()
                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(12000)
                    text = page.inner_text("body")
                    (OUT / f"{name}.html").write_text(page.content(), encoding="utf-8")
                    (OUT / f"{name}.txt").write_text(text, encoding="utf-8")
                    page.screenshot(path=OUT / f"{name}.png")
                    box = page.locator(
                        'textarea:visible, [contenteditable="true"]:visible, [role="textbox"]:visible'
                    )
                    low = text.lower()
                    row.update(
                        status=resp.status if resp else None,
                        final_url=re.sub(r"\?.*", "?...", page.url),
                        title=page.title(),
                        block=find_block(page.url, resp.status if resp else None, text)
                        or next((c for c in CHALLENGE if c in low), None),
                        input_boxes=box.count(),
                        frames=sorted({f.url.split("/")[2] for f in page.frames if "//" in f.url}),
                        terms=[
                            line.strip()[:200]
                            for line in text.splitlines()
                            if re.search(r"terms|privacy|cookie|consent", line, re.I)
                        ][:6],
                    )
                except Exception as e:
                    row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
                finally:
                    context.close()
                report.append(row)
                print(json.dumps(row, ensure_ascii=False, indent=1), flush=True)
        finally:
            browser.close()
    (OUT / "report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
