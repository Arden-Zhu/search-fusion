"""Ask the Gemini web page one search term with Playwright. Sends the prompt once.

New browser, not signed in, not disguised. Stops at a challenge, sign-in or consent page.
Same prompt as ai_claude.py. Output: output/ai_web/gemini_answer.*
"""

import json
import re
import sys
import time
from pathlib import Path

from ai_claude import PROMPT, TERM
from playwright.sync_api import sync_playwright
from serp_probe import find_block

OUT = Path("output/ai_web")
URL = "https://gemini.google.com/app"
BOX = 'div.ql-editor[role="textbox"]'
ANSWER = "model-response"
STABLE, LIMIT = 8, 150  # seconds without change that mean "finished", and the most we wait

LINKS_JS = """() => {
  const found = [];
  const walk = root => {
    for (const a of root.querySelectorAll('a[href]'))
      found.push({href: a.href, text: (a.innerText || a.ariaLabel || '').trim().slice(0, 200)});
    for (const e of root.querySelectorAll('*')) if (e.shadowRoot) walk(e.shadowRoot);
  };
  const answers = document.querySelectorAll('model-response');
  if (answers.length) walk(answers[answers.length - 1]);
  return found;
}"""


def blocked(page, status=None):
    text = page.inner_text("body")
    if "accounts.google.com" in page.url:
        return "sign-in page"
    if any("recaptcha" in f.url or "/sorry/" in f.url for f in page.frames):
        return "captcha frame"
    for dialog in page.locator('[role="dialog"]:visible, [role="alertdialog"]:visible').all():
        words = " ".join(dialog.inner_text().split())
        if "Was this helpful?" not in words:  # that one only explains a word in the answer
            return f"dialog: {words[:300]}"
    return find_block(page.url, status, text)


def save(page, name):
    (OUT / f"{name}.html").write_text(page.content(), encoding="utf-8")
    (OUT / f"{name}.txt").write_text(page.inner_text("body"), encoding="utf-8")
    page.screenshot(path=OUT / f"{name}.png")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    prompt = PROMPT.format(term=TERM)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False)
        context = browser.new_context(
            viewport={"width": 1366, "height": 900}, locale="en-US", color_scheme="light"
        )
        page = context.new_page()
        try:
            resp = page.goto(URL, wait_until="domcontentloaded", timeout=45000)
            page.locator(BOX).wait_for(state="visible", timeout=30000)
            page.wait_for_timeout(3000)
            if why := blocked(page, resp.status if resp else None):
                save(page, "gemini_stopped")
                sys.exit(f"Stopped before sending: {why}")

            page.locator(BOX).click()
            for i, line in enumerate(prompt.split("\n")):
                if i:
                    page.keyboard.press("Shift+Enter")
                page.keyboard.type(line)
            typed = page.locator(BOX).inner_text()
            print("typed:", json.dumps(typed))
            page.mouse.move(5, 5)  # off the answer, so that no explanation pops up over it
            page.wait_for_timeout(1000)
            start = time.perf_counter()
            page.keyboard.press("Enter")  # the only send

            last, changed, why = "", time.perf_counter(), None
            while time.perf_counter() - start < LIMIT:
                page.wait_for_timeout(1000)
                if why := blocked(page):
                    break
                loc = page.locator(ANSWER)
                now = loc.last.inner_text() if loc.count() else ""
                if now != last:
                    last, changed = now, time.perf_counter()
                elif len(last) > 200 and time.perf_counter() - changed > STABLE:
                    break
            seconds = changed - start
            page.set_viewport_size({"width": 1366, "height": 2600})  # show the whole answer
            page.wait_for_timeout(2000)
            save(page, "gemini_answer")
            links = page.evaluate(LINKS_JS)

            source_buttons = [
                b.inner_text().strip() or b.get_attribute("aria-label") or ""
                for b in page.locator(f"{ANSWER} button:visible").all()
            ]
            opened = False
            sources = page.locator("button:visible", has_text="Sources")
            if not why and sources.count():
                sources.last.click()
                page.wait_for_timeout(3000)
                opened = True
                save(page, "gemini_sources")
                links += [x for x in page.evaluate(LINKS_JS) if x not in links]
            result = {
                "ai": "Gemini (web)", "term": TERM, "prompt": prompt, "seconds": round(seconds, 1),
                "stopped": why, "final_url_path": page.url.split("?")[0].split(".com")[-1][:30],
                "answer": last, "words": len(last.split()), "links": links,
                "urls_in_text": re.findall(r"https?://[^\s)\]>]+", last),
                "answer_buttons": source_buttons, "sources_opened": opened,
            }  # fmt: skip
            (OUT / "gemini_answer.json").write_text(
                json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
            )
            print(f"stopped: {why} | {seconds:.0f} s | {result['words']} words | links {len(links)}")
            print("buttons in answer:", source_buttons)
            print(last[:4000])
            for x in links:
                print("  ", x["text"][:80], "|", x["href"][:150])
        finally:
            context.close()
            browser.close()


if __name__ == "__main__":
    main()
