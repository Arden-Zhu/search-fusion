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
    threading.Thread(target=_warm_up, daemon=True).start()
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: subprocess.Popen([CONFIG["web"]["edge"], url])).start()
    print(f"Search Fusion: {url}  (Ctrl+C stops it)", flush=True)
    create_app().run(host="127.0.0.1", port=CONFIG["web"]["port"], threaded=True)


def _warm_up():
    """Load the embedding model now, so the first suggestions while typing come quickly."""
    try:
        from .similar import model

        model()
    except Exception:  # no model files: there will be no suggestions
        pass


if __name__ == "__main__":
    main()
