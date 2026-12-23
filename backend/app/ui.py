"""The built frontend (OP1, ADR 0207): served at ``/`` when ``CHARTLAB_UI_DIR`` names a build,
and rebuilt by the launcher (``app.serve``) when the frontend's code changed.

A build is keyed by the frontend's git tree at HEAD (``git rev-parse HEAD:frontend``), written in
the build as ``.chartlab-build``: a pull that changed the frontend, a pinned rollback commit, a
first run with no build and a failed build all rebuild on the next start, and a pull that did not
touch the frontend does not.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

STAMP = ".chartlab-build"

# Set here, not by mimetypes: on Windows it reads the registry, where .js can be text/plain, and
# the browser refuses a module script of that type (a blank page).
_TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".webmanifest": "application/manifest+json",
}


class _Build(StaticFiles):
    """``frontend/dist``: ``index.html`` revalidated on every load, the hashed assets kept."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        # An unknown API path stays the API's 404; the URL's path, since ``path`` has the
        # system's separators (``api\\nope`` on Windows).
        route = str(scope["path"])
        if route == "/api" or route.startswith("/api/"):
            raise HTTPException(404)
        return await super().get_response(path, scope)

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        kind = _TYPES.get(Path(full_path).suffix.lower())
        if kind is not None:
            response.headers["content-type"] = kind
        # Vite names each asset by its content's hash; index.html names the current ones.
        hashed = str(scope["path"]).startswith("/assets/")
        response.headers["cache-control"] = (
            "public, max-age=31536000, immutable" if hashed else "no-cache"
        )
        return response


def mount(app: FastAPI, directory: Path | None) -> None:
    """Serve the build at ``/``, after the API's routes; none (or no ``index.html``): API only."""
    if directory is not None and (directory / "index.html").is_file():
        app.mount("/", _Build(directory=directory, html=True), name="ui")


def stamp(frontend: Path) -> str | None:
    """The frontend's git tree at HEAD, the build's key; None outside a git checkout."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed arguments
            ["git", "-C", str(frontend.parent), "rev-parse", f"HEAD:{frontend.name}"],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:  # no git
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def fresh(dist: Path, key: str | None) -> bool:
    """A build of this key (no key: any build)."""
    if not (dist / "index.html").is_file():
        return False
    if key is None:
        return True
    try:
        return (dist / STAMP).read_text(encoding="ascii").strip() == key
    except OSError:
        return False


def build(frontend: Path, dist: Path, key: str | None) -> None:
    """Build into ``<dist>-new``, then swap it in: a failed build leaves the last one in place.

    Vite is run by node itself (no ``npm.cmd`` or ``npx.cmd`` on Windows) and without the
    typecheck of ``npm run build``, which CI runs.
    """
    node = shutil.which("node")
    vite = frontend / "node_modules" / "vite" / "bin" / "vite.js"
    if node is None or not vite.is_file():
        raise FileNotFoundError("node or the frontend's libraries are missing: run setup")
    new = dist.with_name(f"{dist.name}-new")
    old = dist.with_name(f"{dist.name}-old")
    shutil.rmtree(new, ignore_errors=True)
    subprocess.run(  # noqa: S603 - node's own path and fixed arguments
        [node, str(vite), "build", "--outDir", str(new), "--emptyOutDir"],
        cwd=frontend,
        check=True,
    )
    (new / STAMP).write_text(key or "", encoding="ascii")
    shutil.rmtree(old, ignore_errors=True)
    if dist.exists():
        dist.rename(old)
    new.rename(dist)
    shutil.rmtree(old, ignore_errors=True)
