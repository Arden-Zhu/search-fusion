"""Does Chrome come to the front when a script is started by a button in a web page?

The page is open in Edge. The button makes Flask start this file in "probe" mode, which opens a
local page in the default browser (Chrome) and only looks at which window is in front. If Chrome
does not come by itself, it tries to bring that one window forward. The last try presses the Alt
key once. Nothing else is typed, the clipboard is not used, and no outside site is opened.

Usage: python experiments/flask_focus_test.py     (then open http://127.0.0.1:5000 in Edge)
"""

import ctypes
import json
import subprocess
import sys
import time
import uuid
import webbrowser
from ctypes import wintypes
from pathlib import Path

from flask import Flask, jsonify

PORT = 5000
RESULT = Path("output/flask_focus.json")
user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
app = Flask(__name__)
job = {"process": None}

PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8"><title>Focus test</title>
<style>body{font:18px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;max-width:720px;margin:60px auto;padding:0 16px}
button{font:inherit;padding:12px 28px}pre{background:#f3f3f3;padding:12px;white-space:pre-wrap}</style>
<h1>小测试：Chrome 能否自动跳到最前面</h1>
<p>点按钮后，请 <b>20 秒内不要动鼠标和键盘</b>。会打开一个 Chrome 页面，不用管它，可以之后自己关掉。</p>
<button id="go">开始测试</button><pre id="out">还没开始</pre>
<script>
const out = document.getElementById('out');
document.getElementById('go').addEventListener('click', async () => {
  out.textContent = '测试中，请不要动...';
  const r = await fetch('/api/test', {method: 'POST'});
  if (!r.ok) { out.textContent = '正在测试，没有再启动'; return; }
  const timer = setInterval(async () => {
    const s = await (await fetch('/api/test')).json();
    if (!s.running) { clearInterval(timer); out.textContent = JSON.stringify(s.result, null, 1); }
  }, 1000);
});
</script></html>"""


def front():
    """Process name and title of the window in front."""
    hwnd = user32.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(300)
    user32.GetWindowTextW(hwnd, title, 300)
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    name = ctypes.create_unicode_buffer(300)
    size = wintypes.DWORD(300)
    if handle:
        kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
        kernel32.CloseHandle(handle)
    return Path(name.value).name.lower(), title.value


def find_window(mark):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        title = ctypes.create_unicode_buffer(300)
        user32.GetWindowTextW(hwnd, title, 300)
        if mark in title.value and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    return found[0] if found else None


def wait_front(mark, seconds):
    start = time.perf_counter()
    while time.perf_counter() - start < seconds:
        name, title = front()
        if mark in title:
            return round(time.perf_counter() - start, 1), name
        time.sleep(0.1)
    return None, None


def probe():
    mark = "focus" + uuid.uuid4().hex[:8]
    result = {"before": front()[0]}  # only the program name: other titles are private
    webbrowser.open(f"http://127.0.0.1:{PORT}/target/{mark}")
    seconds, name = wait_front(mark, 8)
    result["came_by_itself"] = seconds is not None
    result["seconds"], result["program"] = seconds, name
    if seconds is None:
        result["front_after_8s"] = front()[0]
        hwnd = find_window(mark)
        result["window_found"] = bool(hwnd)
        if hwnd:
            for step in ("SetForegroundWindow", "restore, then SetForegroundWindow", "Alt key first"):
                if step.startswith("restore") and user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)
                if step.startswith("Alt"):  # lets this process set the front window
                    user32.keybd_event(0x12, 0, 0, 0)
                    user32.keybd_event(0x12, 0, 2, 0)
                user32.SetForegroundWindow(hwnd)
                seconds, name = wait_front(mark, 2)
                if seconds is not None:
                    result["brought_by"], result["program"] = step, name
                    break
    RESULT.parent.mkdir(exist_ok=True)
    RESULT.write_text(json.dumps(result, indent=1), encoding="utf-8")


@app.get("/")
def page():
    return PAGE


@app.get("/target/<mark>")
def target(mark):
    safe = "".join(c for c in mark if c.isalnum())
    return f"<!doctype html><meta charset=utf-8><title>{safe}</title><h1>测试页，可以关掉</h1>"


def running():
    return job["process"] is not None and job["process"].poll() is None


@app.post("/api/test")
def start():
    if running():
        return jsonify(error="already running"), 409
    RESULT.unlink(missing_ok=True)
    job["process"] = subprocess.Popen([sys.executable, __file__, "probe"])
    return jsonify(started=True)


@app.get("/api/test")
def status():
    result = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() else None
    return jsonify(running=running(), result=result)


if __name__ == "__main__":
    if "probe" in sys.argv:
        probe()
    else:
        app.run(host="127.0.0.1", port=PORT, debug=False)
