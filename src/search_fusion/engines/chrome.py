"""Google and Yahoo in the user's own Chrome: open a results page, take a long screenshot, copy the
HTML with Ctrl+A and Ctrl+C, and close the tab with Ctrl+W.

Keys are sent only while our results tab is the active tab of the foreground window. The clipboard
is read only if our Ctrl+C changed it and the copy came from our results page, so earlier clipboard
content is never read (it is overwritten, though). Nothing is clicked. A challenge page has another
title and address, so it fails these checks: the engine stops, and the page is left for the user.
E-mail addresses are removed from the copied HTML.
"""

import ctypes
import io
import random
import re
import subprocess
import time
from ctypes import wintypes
from urllib.parse import parse_qs, quote_plus, urlsplit

import numpy as np
from bs4 import BeautifulSoup
from PIL import Image, ImageGrab

from ..config import CONFIG
from . import EngineStopped, Page, parse
from .blocks import says_no_results

ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real pixels, before any window is measured

SITES = {
    # address, paging parameter for the n-th page (from 0), query parameter, results column
    "google": ("https://www.google.com/search?q={q}&hl=en&gl=us", lambda n: f"&start={n * 10}", "q", (270, 970)),
    "yahoo": ("https://search.yahoo.com/search?p={q}", lambda n: f"&b={n * 7 + 1}&pz=7", "p", (60, 960)),
}  # fmt: skip

# Geometry of a maximized Chrome window at 1920x1080 and 100% scaling
TOP_CROP = 150  # tab strip, address bar and bookmarks
BOTTOM_CROP = 14
STICKY = 150  # page headers that stay on screen while scrolling
MAX_SHOTS = 20

KEY_CTRL, KEY_A, KEY_C, KEY_W, KEY_DOWN = 0x11, 0x41, 0x43, 0x57, 0x28
SW_MAXIMIZE = 3

user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
user32.GetClipboardData.restype = wintypes.HANDLE
user32.GetClipboardData.argtypes = [wintypes.UINT]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
kernel32.GlobalSize.restype = ctypes.c_size_t
kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
CF_HTML = user32.RegisterClipboardFormatW("HTML Format")


def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def press(*keys):
    for k in keys:
        user32.keybd_event(k, 0, 0, 0)
    for k in reversed(keys):
        user32.keybd_event(k, 0, 2, 0)


def window_title(hwnd):
    buf = ctypes.create_unicode_buffer(1024)
    user32.GetWindowTextW(hwnd, buf, 1024)
    return buf.value


def is_ours(hwnd, term):
    """Our results tab is the active tab of the foreground window."""
    title = window_title(hwnd)
    return (
        user32.GetForegroundWindow() == hwnd
        and title.endswith("Google Chrome")
        and plain(title).startswith(plain(term))
    )


def check(hwnd, term):
    if not is_ours(hwnd, term):
        raise EngineStopped("our results tab in Chrome is not active (a challenge page, or the "
                            "mouse or keyboard was used)")


def open_page(url, term):
    subprocess.Popen([CONFIG["chrome"]["path"], url])
    time.sleep(6)
    for _ in range(15):
        hwnd = user32.GetForegroundWindow()
        if is_ours(hwnd, term):
            if not user32.IsZoomed(hwnd):
                user32.ShowWindow(hwnd, SW_MAXIMIZE)
                time.sleep(1.5)
            return hwnd
        time.sleep(1)
    title = window_title(user32.GetForegroundWindow())
    raise EngineStopped(f"the results page did not open in Chrome; the window says: {title[:80]}")


def close_tab(hwnd, term):
    if is_ours(hwnd, term):
        press(KEY_CTRL, KEY_W)
        time.sleep(0.5)


def read_clipboard_html():
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.1)
    else:
        raise EngineStopped("the clipboard is busy")
    try:
        handle = user32.GetClipboardData(CF_HTML)
        if not handle:
            raise EngineStopped("no HTML on the clipboard")
        ptr = kernel32.GlobalLock(handle)
        try:
            raw = ctypes.string_at(ptr, kernel32.GlobalSize(handle))
        finally:
            kernel32.GlobalUnlock(handle)
        return raw.rstrip(bytes(1)).decode("utf-8", "replace")
    finally:
        user32.CloseClipboard()


def from_our_page(source_url, name, term):
    host, _, param, _ = SITES[name]
    parts = urlsplit(source_url)
    asked = parse_qs(parts.query).get(param, [""])[0]
    return parts.netloc == urlsplit(host).netloc and plain(asked) == plain(term)


def copy_html(hwnd, name, term):
    before = user32.GetClipboardSequenceNumber()
    check(hwnd, term)
    press(KEY_CTRL, KEY_A)
    time.sleep(0.6)
    check(hwnd, term)
    press(KEY_CTRL, KEY_C)
    time.sleep(1.5)
    if user32.GetClipboardSequenceNumber() == before:
        raise EngineStopped("Ctrl+C did not change the clipboard")
    text = read_clipboard_html()
    source = re.search(r"^SourceURL:(\S+)", text, re.M)
    if not source or not from_our_page(source.group(1), name, term):
        raise EngineStopped("the copied page is not our results page")
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email removed]", text)


def grab(hwnd, column):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    img = ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom), all_screens=True)
    return img.crop((column[0], TOP_CROP, column[1], img.height - BOTTOM_CROP)).convert("RGB")


def shift_between(a, b):
    """How many pixels the content moved up from capture a to capture b."""
    ga = np.asarray(a.convert("L"), dtype=np.int16)
    gb = np.asarray(b.convert("L"), dtype=np.int16)
    h = ga.shape[0]
    diffs = [np.abs(ga[STICKY + s : h] - gb[STICKY : h - s]).mean() for s in range(h - STICKY - 120)]
    return int(np.argmin(diffs))


def long_screenshot(hwnd, term, column):
    """Scroll with the Down arrow and stitch the captures together."""
    last = grab(hwnd, column)
    pieces = [np.asarray(last)]
    for _ in range(MAX_SHOTS):
        for _ in range(9):  # about 360 px
            check(hwnd, term)
            press(KEY_DOWN)
            time.sleep(0.04)
        time.sleep(1.2)
        img = grab(hwnd, column)
        check(hwnd, term)  # checked after the capture too
        s = shift_between(last, img)
        if s == 0:
            break
        pieces.append(np.asarray(img)[img.height - s :])
        last = img
    buf = io.BytesIO()
    Image.fromarray(np.vstack(pieces)).save(buf, "PNG")
    return buf.getvalue()


def pages(name, term):
    """Yield the results pages of Google or Yahoo, one by one, until the caller stops."""
    template, paging, _, column = SITES[name]
    first = template.format(q=quote_plus(term))
    low, high = CONFIG["internet"]["page_pause_seconds"]
    for n in range(CONFIG["internet"]["max_pages"]):
        if n:
            time.sleep(random.uniform(low, high))
        url = first + (paging(n) if n else "")
        hwnd = open_page(url, term)
        try:
            png = long_screenshot(hwnd, term, column)  # first: Ctrl+A leaves the page highlighted
            html = copy_html(hwnd, name, term)
        finally:
            close_tab(hwnd, term)
        soup = BeautifulSoup(html[html.index("<") :], "lxml")
        rows = list(getattr(parse, name)(soup))
        yield Page(n + 1, url, html, png, rows, not rows and says_no_results(soup.get_text(" ")))
        if not rows:
            return
