"""Start Search Fusion: python -m search_fusion [--no-browser]

Runs the web server on this computer only, and opens the GUI in Edge (Chrome is kept free for the
Google and Yahoo searches).
"""

import subprocess
import sys
import threading

from .config import CONFIG
from .web import create_app


def main():
    url = f"http://127.0.0.1:{CONFIG['web']['port']}/"
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: subprocess.Popen([CONFIG["web"]["edge"], url])).start()
    print(f"Search Fusion: {url}  (Ctrl+C stops it)", flush=True)
    create_app().run(host="127.0.0.1", port=CONFIG["web"]["port"], threaded=True)


if __name__ == "__main__":
    main()
