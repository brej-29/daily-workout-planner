"""Kinetic desktop launcher.

Starts the Streamlit server on a free local port and opens Kinetic in its own
native window (pywebview: Edge WebView2 on Windows, WebKit on macOS). If
pywebview is not installed it falls back to the default browser.

    python launcher.py              # desktop window
    Kinetic.exe                     # the same, frozen by PyInstaller

The frozen executable re-invokes itself with ``--serve PORT`` to run the
server in a child process, so the GUI keeps the main thread.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

SPLASH = """<!doctype html><html><body style="margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
background:radial-gradient(900px 600px at 80% -10%,rgba(255,91,35,.18),transparent 60%),#09090B;color:#F3EEE6;
font-family:system-ui,sans-serif;overflow:hidden"><div style="text-align:center">
<div style="font-weight:900;font-size:64px;letter-spacing:.18em">KINETIC</div>
<div style="margin:22px auto 0;width:220px;height:3px;border-radius:3px;background:rgba(255,255,255,.08);overflow:hidden">
<div style="width:40%;height:100%;background:linear-gradient(90deg,#FF5B23,#FF3E7A);animation:l 1.1s ease-in-out infinite"></div></div>
<div style="margin-top:18px;font:500 11px monospace;letter-spacing:.3em;color:#8C877F">WARMING UP</div></div>
<style>@keyframes l{0%{transform:translateX(-100%)}100%{transform:translateX(260%)}}</style></body></html>"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def serve(port: int) -> None:
    os.chdir(ROOT)  # Streamlit reads .streamlit/config.toml from the working directory
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", str(ROOT / "app.py"),
        "--global.developmentMode=false",
        f"--server.port={port}", "--server.address=127.0.0.1", "--server.headless=true",
        "--server.fileWatcherType=none", "--browser.gatherUsageStats=false",
    ]
    sys.exit(stcli.main())


def wait_ready(port: int, server: subprocess.Popen, timeout: float = 90) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline and server.poll() is None:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.25)
    return False


def main() -> None:
    if "--serve" in sys.argv:
        serve(int(sys.argv[sys.argv.index("--serve") + 1]))
        return

    port = free_port()
    cmd = [sys.executable, "--serve", str(port)] if FROZEN else [sys.executable, str(Path(__file__).resolve()), "--serve", str(port)]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    server = subprocess.Popen(cmd, creationflags=flags)
    url = f"http://127.0.0.1:{port}"
    try:
        try:
            import webview  # type: ignore
        except ImportError:
            webview = None
        if webview is None or "--browser" in sys.argv:
            if wait_ready(port, server):
                webbrowser.open(url)
            server.wait()
            return
        window = webview.create_window("Kinetic", html=SPLASH, width=1380, height=900, min_size=(960, 680),
                                       background_color="#09090B")

        def boot() -> None:
            if wait_ready(port, server):
                window.load_url(url)
            else:
                window.load_html(SPLASH.replace("WARMING UP", "KINETIC COULD NOT START. CLOSE THIS WINDOW AND TRY AGAIN."))

        webview.start(boot)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    main()
