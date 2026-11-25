"""Gemini through its web page, with Playwright: not signed in, not disguised, the prompt sent once.

Stops at a challenge, sign-in or consent page; nothing is worked around. Gemini's API account has
no credits, so the web page is used instead.
"""

import re
import time

from playwright.sync_api import sync_playwright

from ..config import CONFIG
from ..engines.blocks import find_block
from . import Answer

URL = "https://gemini.google.com/app"
BOX = 'div.ql-editor[role="textbox"]'
ANSWER = "model-response"
STABLE = 8  # seconds without change that mean the answer is finished


def ask(prompt):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False)
        context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="en-US",
                                      color_scheme="light")  # fmt: skip
        page = context.new_page()
        try:
            resp = page.goto(URL, wait_until="domcontentloaded", timeout=45000)
            page.locator(BOX).wait_for(state="visible", timeout=30000)
            page.wait_for_timeout(3000)
            if why := blocked(page, resp.status if resp else None):
                raise RuntimeError(f"Gemini page stopped before sending: {why}")
            page.locator(BOX).click()
            for i, line in enumerate(prompt.split("\n")):
                if i:
                    page.keyboard.press("Shift+Enter")
                page.keyboard.type(line)
            page.mouse.move(5, 5)  # away from the answer, so that no explanation pops up over it
            page.wait_for_timeout(1000)
            page.keyboard.press("Enter")  # the only send
            text = wait_for_answer(page)
            buttons = [b.inner_text().strip() for b in page.locator(f"{ANSWER} button:visible").all()]
            text = drop_label(drop_glossary_marks(text, buttons))
            raw = {"page": "gemini.google.com, not signed in", "answer": text, "buttons_in_answer": buttons}
            return Answer(text, None, "web", raw)
        finally:
            context.close()
            browser.close()


def wait_for_answer(page):
    start = changed = time.perf_counter()
    last = ""
    while time.perf_counter() - start < CONFIG["ai"]["gemini_wait_seconds"]:
        page.wait_for_timeout(1000)
        if why := blocked(page):
            raise RuntimeError(f"Gemini page stopped: {why}")
        answers = page.locator(ANSWER)
        now = answers.last.inner_text() if answers.count() else ""
        if now != last:
            last, changed = now, time.perf_counter()
        elif len(last) > 200 and time.perf_counter() - changed > STABLE:
            return last.strip()
    if len(last) > 200:
        return last.strip()
    raise RuntimeError("Gemini gave no answer in time")


def blocked(page, status=None):
    if "accounts.google.com" in page.url:
        return "sign-in page"
    if any("recaptcha" in f.url or "/sorry/" in f.url for f in page.frames):
        return "captcha"
    for dialog in page.locator('[role="dialog"]:visible, [role="alertdialog"]:visible').all():
        words = " ".join(dialog.inner_text().split())
        if "Was this helpful?" not in words:  # that one only explains a word in the answer
            return f"dialog: {words[:300]}"
    return find_block(page.url, status, page.inner_text("body"))


def drop_label(text):
    """The page puts "Gemini said" above the answer; it is not part of it."""
    return re.sub(r"^\s*Gemini said\s*", "", text)


def drop_glossary_marks(text, buttons):
    """Gemini turns some terms into buttons that end with '?'; keep the term, drop the '?'."""
    for b in buttons:
        if b.endswith("?") and len(b) > 1 and b[:-1].strip():
            text = text.replace(b, b[:-1].rstrip())
    return text
