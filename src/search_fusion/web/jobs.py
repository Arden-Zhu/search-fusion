"""Start the search script, and notice a script that died."""

import ctypes
import subprocess
import sys
from datetime import datetime, timedelta

from ..config import ROOT, data_dir

STILL_ACTIVE = 259
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def start(cur, search_id):
    """Run the search in its own process. Its output goes to data/search_<id>/run.log."""
    folder = ROOT / data_dir() / f"search_{search_id}"
    folder.mkdir(parents=True, exist_ok=True)
    log = open(folder / "run.log", "a", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "search_fusion.run", "--search-id", str(search_id)],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=_env(),
    )  # fmt: skip
    log.close()  # the child keeps its own handle
    cur.execute("UPDATE search SET process_id = ? WHERE search_id = ?", process.pid, search_id)
    return process.pid


def _env():
    import os

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def alive(pid):
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def reap(cur):
    """A running search whose process is gone is marked failed, so a new search can start."""
    for r in cur.execute("SELECT search_id, process_id, started_at FROM search WHERE status = 'running'").fetchall():
        gone = not alive(r.process_id) if r.process_id else datetime.now() - r.started_at > timedelta(minutes=2)
        if gone:
            cur.execute(
                "UPDATE search_source SET status = 'failed', error = COALESCE(error, 'The search stopped unexpectedly'), "
                "finished_at = COALESCE(finished_at, SYSDATETIME()) WHERE search_id = ? AND status IN ('waiting', 'running')",
                r.search_id,
            )  # fmt: skip
            done = cur.execute(
                "SELECT COUNT(*) FROM search_source WHERE search_id = ? AND status = 'done'", r.search_id
            ).fetchone()[0]
            cur.execute(
                "UPDATE search SET status = ?, error = COALESCE(error, 'The search stopped unexpectedly'), "
                "finished_at = SYSDATETIME() WHERE search_id = ?", "done" if done else "failed", r.search_id,
            )  # fmt: skip
