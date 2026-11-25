"""Open results pages in the default browser (Chrome), take a long screenshot, copy the HTML.

Sends only Ctrl+A, Ctrl+C and the Down arrow, and only while our results tab is active. The
clipboard is read only if our Ctrl+C changed it and its source is our page, so earlier clipboard
content is never read (it is overwritten, though). A challenge page has a different address, so it
fails that check and nothing is saved. E-mail addresses are removed. Nothing is clicked.

Usage: python experiments/chrome_copy.py google|yahoo [pages]
"""

import ctypes
import random
import re
import sys
import time
import webbrowser
from ctypes import wintypes
from pathlib import Path
from urllib.parse import quote_plus

ctypes.windll.shcore.SetProcessDpiAwareness(2)  # before any window is touched

import numpy as np  # noqa: E402
from PIL import Image, ImageGrab  # noqa: E402

TERM = "Childhood cancer early diagnosis methods"
ENGINES = {
    # address, the paging parameter for the n-th page (counting from 0), and the results column
    "google": (
        "https://www.google.com/search?q={q}&hl=en&gl=us",
        lambda n: f"&start={n * 10}",
        (270, 970),
    ),
    "yahoo": (
        "https://search.yahoo.com/search?p={q}",
        lambda n: f"&b={n * 7 + 1}&pz=7",
        (60, 960),
    ),
}
OUT = Path("output/pages")

# Geometry for a maximized window at 1920x1080, 100% scaling
TOP_CROP = 150  # tab strip, address bar and bookmarks
BOTTOM_CROP = 14
STICKY = 150  # page headers stay on screen while scrolling
MAX_SHOTS = 20

user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
user32.GetClipboardData.restype = wintypes.HANDLE
user32.GetClipboardData.argtypes = [wintypes.UINT]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
kernel32.GlobalSize.restype = ctypes.c_size_t
kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
CF_HTML = user32.RegisterClipboardFormatW("HTML Format")


class Stop(Exception):
    pass


def press(*keys):
    for k in keys:
        user32.keybd_event(k, 0, 0, 0)
    for k in reversed(keys):
        user32.keybd_event(k, 0, 2, 0)


def check_active(hwnd, term):
    """Our results tab must be the active tab of the foreground window."""
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    ours = buf.value.startswith(term) and "Chrome" in buf.value
    if user32.GetForegroundWindow() != hwnd or not ours:
        raise Stop("our results tab is not active")


def open_page(url, term):
    webbrowser.open(url, new=2)
    time.sleep(6)
    for _ in range(15):
        hwnd = user32.GetForegroundWindow()
        try:
            check_active(hwnd, term)
            return hwnd
        except Stop:
            time.sleep(1)
    raise Stop("our results tab did not become active")


def read_clipboard_html():
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.1)
    else:
        raise Stop("the clipboard is busy")
    try:
        handle = user32.GetClipboardData(CF_HTML)
        if not handle:
            raise Stop("no HTML on the clipboard")
        ptr = kernel32.GlobalLock(handle)
        try:
            raw = ctypes.string_at(ptr, kernel32.GlobalSize(handle))
        finally:
            kernel32.GlobalUnlock(handle)
        return raw.rstrip(bytes(1)).decode("utf-8", "replace")
    finally:
        user32.CloseClipboard()


def copy_html(hwnd, term, prefix):
    before = user32.GetClipboardSequenceNumber()
    check_active(hwnd, term)
    press(0x11, 0x41)  # Ctrl+A
    time.sleep(0.6)
    check_active(hwnd, term)
    press(0x11, 0x43)  # Ctrl+C
    time.sleep(1.5)
    if user32.GetClipboardSequenceNumber() == before:
        raise Stop("Ctrl+C did not change the clipboard")
    text = read_clipboard_html()
    source = re.search(r"^SourceURL:(\S+)", text, re.M)
    if not source or not source.group(1).startswith(prefix):
        raise Stop("the copied page is not our results page")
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
    diffs = [
        np.abs(ga[STICKY + s : h] - gb[STICKY : h - s]).mean() for s in range(h - STICKY - 120)
    ]
    return int(np.argmin(diffs))


def long_screenshot(hwnd, term, column):
    last = grab(hwnd, column)
    pieces = [np.asarray(last)]
    for _ in range(MAX_SHOTS):
        for _ in range(9):  # about 360 px
            check_active(hwnd, term)
            press(0x28)  # Down arrow
            time.sleep(0.04)
        time.sleep(1.2)
        img = grab(hwnd, column)
        check_active(hwnd, term)  # checked after the capture too
        s = shift_between(last, img)
        if s == 0:
            break
        pieces.append(np.asarray(img)[img.height - s :])
        last = img
    return Image.fromarray(np.vstack(pieces))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    engine = sys.argv[1]
    pages = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    template, paging, column = ENGINES[engine]
    url = template.format(q=quote_plus(TERM))
    OUT.mkdir(parents=True, exist_ok=True)
    for n in range(pages):
        if n:
            time.sleep(random.uniform(10, 20))
        try:
            hwnd = open_page(url + (paging(n) if n else ""), TERM)
            img = long_screenshot(hwnd, TERM, column)  # first: Ctrl+A leaves the page highlighted
            text = copy_html(hwnd, TERM, url.split("&")[0])
        except Stop as e:
            print(f"{engine} page {n + 1}: stopped, {e}")
            return
        (OUT / f"{engine}{n + 1}.html").write_text(text, encoding="utf-8")
        img.save(OUT / f"{engine}{n + 1}.png")
        print(f"{engine} page {n + 1}: {len(text) // 1024} KB, screenshot {img.size}", flush=True)


if __name__ == "__main__":
    main()
