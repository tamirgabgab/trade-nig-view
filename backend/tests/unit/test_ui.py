"""The built page served by the backend, its build key and its rebuild (OP1, ADR 0207)."""

from __future__ import annotations

import asyncio
import errno
import os
import socket
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException
from starlette.types import Scope

from app import serve, ui
from app.config import Settings
from app.main import create_app


def _dist(root: Path) -> Path:
    dist = root / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>ChartLab</title>", encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("export {};", encoding="utf-8")
    (dist / "assets" / "index-abc123.css").write_text("body{}", encoding="utf-8")
    return dist


@pytest.fixture
def page(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    built = settings.model_copy(update={"chartlab_ui_dir": _dist(tmp_path)})
    with TestClient(create_app(built)) as c:
        yield c


def test_the_page_is_served_at_the_root_and_revalidated(page: TestClient) -> None:
    r = page.get("/")
    assert r.status_code == 200
    assert r.text.startswith("<!doctype html>")
    assert r.headers["cache-control"] == "no-cache"


def test_the_hashed_assets_are_kept_with_their_types(
    page: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Windows' registry can map .js to text/plain: the type must not come from mimetypes.
    def registry(*_: object) -> tuple[str, None]:
        return ("text/plain", None)

    monkeypatch.setattr("starlette.responses.guess_type", registry)
    js = page.get("/assets/index-abc123.js")
    assert js.headers["content-type"] == "text/javascript"
    assert js.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert page.get("/assets/index-abc123.css").headers["content-type"] == "text/css"


def test_the_api_and_its_404_are_unchanged(page: TestClient) -> None:
    assert page.get("/api/health").status_code == 200
    for path in ("/api/nope", "/api"):
        r = page.get(path)
        assert r.status_code == 404
        assert r.headers["content-type"] == "application/problem+json"
    assert page.post("/api/nope").status_code == 404  # not the page's 405
    assert page.get("/assets/missing.js").status_code == 404


def test_the_api_guard_reads_the_url_not_the_systems_path(tmp_path: Path) -> None:
    # Windows: StaticFiles hands its lookup path with backslashes ("api\\nope").
    files = ui._Build(directory=_dist(tmp_path), html=True)  # pyright: ignore[reportPrivateUsage]
    scope: Scope = {"type": "http", "method": "POST", "path": "/api/nope"}
    with pytest.raises(HTTPException) as caught:
        asyncio.run(files.get_response("api\\nope", scope))
    assert caught.value.status_code == 404  # not the page's 405


def test_without_a_build_the_backend_is_the_api_only(client: TestClient) -> None:
    assert client.get("/").status_code == 404
    assert client.get("/api/health").status_code == 200


def test_a_build_is_fresh_only_for_its_key(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    assert not ui.fresh(dist, None)  # none yet
    _dist(tmp_path)
    assert ui.fresh(dist, None)  # no git: any build
    assert not ui.fresh(dist, "tree1")  # no stamp: an older launcher's or a failed one
    (dist / ui.STAMP).write_text("tree1", encoding="ascii")
    assert ui.fresh(dist, "tree1")
    assert not ui.fresh(dist, "tree2")  # the frontend changed (a pull, a rollback)


def test_the_key_is_the_frontends_tree_at_head() -> None:
    key = ui.stamp(serve.FRONTEND)
    done = subprocess.run(
        ["git", "rev-parse", "HEAD:frontend"],  # noqa: S607 - git on PATH
        cwd=serve.FRONTEND.parent,
        capture_output=True,
        text=True,
        check=True,
    )
    assert key == done.stdout.strip()
    assert ui.stamp(Path("/nonexistent/frontend")) is None


def _fake_vite(monkeypatch: pytest.MonkeyPatch, frontend: Path, *, fails: bool) -> None:
    vite = frontend / "node_modules" / "vite" / "bin" / "vite.js"
    vite.parent.mkdir(parents=True)
    vite.touch()

    def which(name: str) -> str:
        return name

    monkeypatch.setattr(ui.shutil, "which", which)

    def run(cmd: list[str], **_: Any) -> None:
        if fails:
            raise subprocess.CalledProcessError(1, cmd)
        out = Path(cmd[cmd.index("--outDir") + 1])
        out.mkdir()
        (out / "index.html").write_text("new", encoding="utf-8")

    monkeypatch.setattr(ui.subprocess, "run", run)


def test_a_build_is_swapped_in_with_its_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dist = _dist(tmp_path)
    _fake_vite(monkeypatch, tmp_path, fails=False)
    ui.build(tmp_path, dist, "tree2")
    assert (dist / "index.html").read_text(encoding="utf-8") == "new"
    assert ui.fresh(dist, "tree2")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dist", "node_modules"]


def test_a_failed_build_keeps_the_last_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dist = _dist(tmp_path)
    _fake_vite(monkeypatch, tmp_path, fails=True)
    with pytest.raises(subprocess.CalledProcessError):
        ui.build(tmp_path, dist, "tree2")
    assert (dist / "index.html").read_text(encoding="utf-8").startswith("<!doctype")
    assert not ui.fresh(dist, "tree2")  # tried again on the next start


def test_no_node_is_a_clear_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))  # no node on it
    with pytest.raises(FileNotFoundError, match="run setup"):
        ui.build(tmp_path, tmp_path / "dist", "tree")


def test_a_taken_page_port_leaves_the_api_running(capsys: pytest.CaptureFixture[str]) -> None:
    taken = serve.bind("127.0.0.1", 0)
    taken.listen()  # a running server's (Vite's, say)
    port = taken.getsockname()[1]
    try:
        assert serve.page_sockets(port) == []
        assert f"port {port} is taken" in capsys.readouterr().err
    finally:
        taken.close()


class _Socket:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_a_server_on_ipv6_alone_takes_the_page_port(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Vite binds ::1 alone: localhost would reach it, so 127.0.0.1 alone is not the page.
    ipv4 = _Socket()

    def bind(host: str, port: int) -> _Socket:
        if host == "::1":
            raise OSError(errno.EADDRINUSE, "in use")
        return ipv4

    monkeypatch.setattr(serve, "bind", bind)
    assert serve.page_sockets(5173) == []
    assert ipv4.closed
    assert "port 5173 is taken" in capsys.readouterr().err


def test_no_ipv6_serves_the_page_on_127_0_0_1_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    ipv4 = _Socket()

    def bind(host: str, port: int) -> _Socket:
        if host == "::1":
            raise OSError(errno.EAFNOSUPPORT, "no IPv6")
        return ipv4

    monkeypatch.setattr(serve, "bind", bind)
    assert serve.page_sockets(5173) == [ipv4]
    assert not ipv4.closed


def test_the_page_listens_on_this_machine_only() -> None:
    free = serve.bind("127.0.0.1", 0)
    port = free.getsockname()[1]
    free.close()
    sockets = serve.page_sockets(port)
    try:
        assert sockets
        assert {s.getsockname()[0] for s in sockets} <= {"127.0.0.1", "::1"}
        assert all(s.type == socket.SOCK_STREAM for s in sockets)
    finally:
        for s in sockets:
            s.close()


def _phone_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder of the test's own; the port's variable is put back after it."""
    monkeypatch.setenv("CHARTLAB_PHONE_PORT", "")
    monkeypatch.delenv("CHARTLAB_PHONE_PORT")
    settings = Settings(chartlab_data_dir=tmp_path)
    monkeypatch.setattr(serve, "get_settings", lambda: settings)
    (tmp_path / "phone").mkdir()
    return tmp_path / "phone" / "address.txt"


def test_the_phones_port_opens_only_once_it_was_set_up_and_on_this_machine_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    address = _phone_data(tmp_path, monkeypatch)
    assert serve.phone_sockets(0) == []
    assert "CHARTLAB_PHONE_PORT" not in os.environ
    address.write_text("desk.tail0000.ts.net\n", "utf-8")
    (sock,) = serve.phone_sockets(0)
    try:
        assert sock.getsockname()[0] == "127.0.0.1"
        assert os.environ["CHARTLAB_PHONE_PORT"] == "0"
    finally:
        sock.close()


def test_a_taken_phone_port_leaves_the_door_shut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _phone_data(tmp_path, monkeypatch).write_text("desk.tail0000.ts.net\n", "utf-8")
    taken = serve.bind("127.0.0.1", 0)
    taken.listen()
    port = taken.getsockname()[1]
    try:
        assert serve.phone_sockets(port) == []
        assert "CHARTLAB_PHONE_PORT" not in os.environ
        assert f"port {port} is taken" in capsys.readouterr().err
    finally:
        taken.close()
