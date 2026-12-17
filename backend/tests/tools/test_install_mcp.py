"""``scripts/install_mcp.py`` (XY7, ADR 0179) on a temporary Claude Desktop config: it keeps every
other key and server, backs the file up before a change, says so when run again, removes only its
own entry, and leaves a file that is not JSON as it is. The PowerShell wrapper is ASCII, CRLF."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT

SCRIPTS = REPO_ROOT / "scripts"
OTHER = {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "C:\\x"]}


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("install_mcp", SCRIPTS / "install_mcp.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _script()
    monkeypatch.setattr(module.shutil, "which", lambda _name: "/opt/uv/bin/uv")  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    return module


def _read(path: Path) -> Any:
    return json.loads(path.read_text("utf-8"))


def test_the_entry_runs_the_server_with_python_dash_m(script: ModuleType) -> None:
    wanted = script.entry("/opt/uv/bin/uv", Path("/home/u/chartlab/backend"))
    assert wanted == {
        "command": "/opt/uv/bin/uv",
        "args": [
            "run",
            "--directory",
            str(Path("/home/u/chartlab/backend")),
            "python",
            "-m",
            "app.tools.mcp_server",
        ],
    }
    assert (REPO_ROOT / "backend" / "app" / "tools" / "mcp_server.py").is_file()
    assert script.BACKEND == REPO_ROOT / "backend"


def test_install_keeps_the_rest_backs_up_and_is_idempotent(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "Claude" / "claude_desktop_config.json"
    path.parent.mkdir()
    before = {"globalShortcut": "Ctrl+Space", "mcpServers": {"filesystem": OTHER}}
    path.write_text(json.dumps(before), "utf-8")
    assert script.main(["--config", str(path)]) == 0
    assert "was written to" in capsys.readouterr().out
    after = _read(path)
    assert after["globalShortcut"] == "Ctrl+Space"
    assert after["mcpServers"]["filesystem"] == OTHER
    assert after["mcpServers"]["chartlab"] == script.entry(
        str(Path("/opt/uv/bin/uv").resolve()), script.BACKEND
    )
    [backup] = path.parent.glob("claude_desktop_config.json.*.bak")
    assert json.loads(backup.read_text("utf-8")) == before
    assert script.main(["--config", str(path)]) == 0  # a second run
    assert "already in" in capsys.readouterr().out
    assert len(list(path.parent.glob("*.bak"))) == 1  # nothing written
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")  # no BOM


def test_install_creates_a_missing_file_and_reads_one_saved_with_a_bom(
    script: ModuleType, tmp_path: Path
) -> None:
    fresh = tmp_path / "new" / "claude_desktop_config.json"
    assert script.main(["--config", str(fresh)]) == 0
    assert list(_read(fresh)["mcpServers"]) == ["chartlab"]
    bom = tmp_path / "bom.json"
    bom.write_bytes(b"\xef\xbb\xbf" + json.dumps({"mcpServers": {"x": OTHER}}).encode())
    assert script.main(["--config", str(bom)]) == 0
    assert set(_read(bom)["mcpServers"]) == {"x", "chartlab"}


def test_remove_deletes_only_its_entry(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "claude_desktop_config.json"
    path.write_text(json.dumps({"mcpServers": {"filesystem": OTHER}}), "utf-8")
    assert script.main(["--config", str(path), "--remove"]) == 0
    assert "nothing to remove" in capsys.readouterr().out
    assert not list(tmp_path.glob("*.bak"))
    script.main(["--config", str(path)])
    assert script.main(["--config", str(path), "--remove"]) == 0
    assert "was removed from" in capsys.readouterr().out
    assert _read(path) == {"mcpServers": {"filesystem": OTHER}}
    assert len(list(tmp_path.glob("*.bak"))) == 2  # before each change


@pytest.mark.parametrize("text", ["{not json", '["a list"]', '{"mcpServers": []}'])
def test_a_file_that_is_not_a_config_is_left_as_it_is(
    script: ModuleType, tmp_path: Path, text: str
) -> None:
    path = tmp_path / "claude_desktop_config.json"
    path.write_text(text, "utf-8")
    with pytest.raises(SystemExit, match="left as it is"):
        script.main(["--config", str(path)])
    assert path.read_text("utf-8") == text
    assert not list(tmp_path.glob("*.bak"))


def test_no_uv_on_the_path_writes_nothing(
    script: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(script.shutil, "which", lambda _name: None)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    path = tmp_path / "claude_desktop_config.json"
    assert script.main(["--config", str(path)]) == 1
    assert "uv is not on PATH" in capsys.readouterr().out
    assert not path.exists()


def test_the_default_config_is_claude_desktops(monkeypatch: pytest.MonkeyPatch) -> None:
    script = _script()
    monkeypatch.setattr(script.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(Path("C:/Users/u/AppData/Roaming")))
    assert script.default_config() == Path(
        "C:/Users/u/AppData/Roaming/Claude/claude_desktop_config.json"
    )
    monkeypatch.setattr(script.sys, "platform", "darwin")
    assert script.default_config().parts[-4:] == (
        "Library",
        "Application Support",
        "Claude",
        "claude_desktop_config.json",
    )


def test_the_wrappers() -> None:
    ps1 = (SCRIPTS / "install-mcp.ps1").read_bytes()
    assert ps1.isascii()
    assert b"\r\n" in ps1
    assert b"\n" not in ps1.replace(b"\r\n", b"")  # CRLF only
    text = ps1.decode()
    assert "uv run python ..\\scripts\\install_mcp.py" in text
    assert "[switch]$Remove" in text
    sh = (SCRIPTS / "install-mcp.sh").read_text("utf-8")
    assert "uv run python ../scripts/install_mcp.py" in sh
