"""ChartLab as one process (OP1, ADR 0207): the API on 127.0.0.1:8000 for the tools and the built
page on http://localhost:5173, the address the browser keeps the app's settings under.

The desktop shortcut (``dev.ps1 -Open``) and the background task (``agents-background.ps1``)
start it; development keeps Vite (``dev.ps1`` without ``-Open``, ``dev.sh``). Before it binds, it
rebuilds the page when the frontend's code changed (``app.ui``); a failed build serves the last
one. Both ports listen on this machine only (ADR 0056), and so does the phone's, which opens only
once ``scripts/phone-setup`` ran (PH1, ADR 0320)::

    uv run python -m app.serve
"""

from __future__ import annotations

import errno
import os
import socket
import subprocess
import sys

import uvicorn

from app import ui
from app.config import REPO_ROOT, get_settings
from app.phone import door, pairing

API = ("127.0.0.1", 8000)
UI_PORT = 5173
FRONTEND = REPO_ROOT / "frontend"
DIST = FRONTEND / "dist"


def bind(host: str, port: int) -> socket.socket:
    """A listening address for uvicorn; ``OSError`` when the port is taken."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        if os.name != "nt":  # on Windows it would let a second server share the port
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if family == socket.AF_INET6:
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((host, port))
    except OSError:
        sock.close()
        raise
    return sock


def page_sockets(port: int) -> list[socket.socket]:
    """The page's port on both loopbacks: ``localhost`` may reach either, so a server on one of
    them (Vite binds ::1 alone) takes it. A taken port is a warning, not a stop: the API and the
    paper accounts run on, and the page is on 8000 too."""
    sockets: list[socket.socket] = []
    for host in ("127.0.0.1", "::1"):
        try:
            sockets.append(bind(host, port))
        except OSError as error:
            if host == "::1" and error.errno in (errno.EAFNOSUPPORT, errno.EADDRNOTAVAIL):
                break  # no IPv6 here: 127.0.0.1 serves localhost alone
            for sock in sockets:
                sock.close()
            print(
                f"WARNING: port {port} is taken ({error}); the app is at "
                f"http://127.0.0.1:{API[1]} meanwhile, without the settings saved at {port}",
                file=sys.stderr,
            )
            return []
    return sockets


def phone_sockets(port: int) -> list[socket.socket]:
    """The phone's port, when it was set up; a taken one is a warning, and the door stays shut."""
    if pairing.address(get_settings().chartlab_data_dir / "phone") is None:
        return []
    try:
        sock = bind("127.0.0.1", port)
    except OSError as error:
        print(f"WARNING: the phone's port {port} is taken ({error})", file=sys.stderr)
        return []
    os.environ["CHARTLAB_PHONE_PORT"] = str(port)  # read by create_app
    return [sock]


def refresh_page() -> None:
    """Rebuild the page when the frontend's code changed; a failure keeps the last build."""
    key = ui.stamp(FRONTEND)
    if ui.fresh(DIST, key):
        return
    print("==> The page's code changed: building it (a few seconds)", flush=True)
    try:
        ui.build(FRONTEND, DIST, key)
    except (OSError, subprocess.CalledProcessError) as error:
        kept = "the previous build is served" if (DIST / "index.html").is_file() else "no page"
        print(f"WARNING: building the page failed ({error}): {kept}", file=sys.stderr)


def main() -> None:
    refresh_page()
    os.environ["CHARTLAB_UI_DIR"] = str(DIST)  # read by create_app; no build there: the API only
    sockets = [bind(*API), *page_sockets(UI_PORT), *phone_sockets(door.PORT)]
    get_settings.cache_clear()  # the phone's port above
    # timeout_graceful_shutdown: an open page holds the live-price stream (/api/live) forever.
    config = uvicorn.Config("app.main:create_app", factory=True, timeout_graceful_shutdown=3)
    uvicorn.Server(config).run(sockets=sockets)


if __name__ == "__main__":
    main()
