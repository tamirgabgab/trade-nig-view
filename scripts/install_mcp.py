"""Write, check or remove ChartLab's entry in Claude Desktop's config (XY7, ADR 0179).

Claude Desktop reads its local MCP servers from ``claude_desktop_config.json`` (Windows:
``%APPDATA%\\Claude``; macOS: ``~/Library/Application Support/Claude``; Linux:
``~/.config/Claude``), under ``mcpServers``, each a ``command`` with its ``args``. This script sets
the ``chartlab`` entry to ``<uv> run --directory <backend> python -m app.tools.mcp_server``
(absolute paths; no uv-made ``.exe``: Smart App Control), keeps every other key and entry, and
backs the file up before any change. Run again, it says the entry is already there; ``--remove``
deletes it. A file that is not JSON is left as it is. Quit Claude Desktop fully (its tray icon too)
and start it again after a change. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

NAME = "chartlab"
BACKEND = Path(__file__).resolve().parents[1] / "backend"
RESTART = "Quit Claude Desktop fully (its tray icon too) and start it again."


def default_config() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"
    return Path.home() / ".config/Claude/claude_desktop_config.json"


def entry(uv: str, backend: Path) -> dict[str, Any]:
    """The server's command: the app's own environment, ``python -m`` (ADR 0179)."""
    args = ["run", "--directory", str(backend), "python", "-m", "app.tools.mcp_server"]
    return {"command": uv, "args": args}


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text("utf-8-sig")  # Notepad may have saved it with a BOM
    try:
        config = json.loads(text) if text.strip() else {}
    except ValueError as error:
        raise SystemExit(f"{path} is not valid JSON ({error}); it was left as it is.") from error
    if not isinstance(config, dict) or not isinstance(config.get("mcpServers", {}), dict):
        raise SystemExit(f"{path} is not a Claude Desktop config; it was left as it is.")
    return config


def _write(path: Path, config: dict[str, Any]) -> Path | None:
    """Back the file up (when there is one), then replace it whole."""
    backup = None
    if path.exists():
        backup = path.with_name(f"{path.name}.{datetime.now():%Y%m%d-%H%M%S-%f}.bak")
        shutil.copy2(path, backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", "utf-8")
    temporary.replace(path)
    return backup


def install(path: Path, wanted: dict[str, Any]) -> str:
    config = _read(path)
    servers: dict[str, Any] = config.setdefault("mcpServers", {})
    if servers.get(NAME) == wanted:
        return f"ChartLab's MCP server is already in {path}."
    servers[NAME] = wanted
    backup = _write(path, config)
    saved = f" (the old file is {backup.name})" if backup else ""
    return f"ChartLab's MCP server was written to {path}{saved}. {RESTART}"


def remove(path: Path) -> str:
    config = _read(path)
    servers: dict[str, Any] = config.get("mcpServers", {})
    if NAME not in servers:
        return f"ChartLab's MCP server is not in {path}: nothing to remove."
    del servers[NAME]
    backup = _write(path, config)
    saved = f" (the old file is {backup.name})" if backup else ""
    return f"ChartLab's MCP server was removed from {path}{saved}. {RESTART}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--remove", action="store_true", help="delete ChartLab's entry")
    p.add_argument("--config", type=Path, default=None, help="the config file (default: Claude's)")
    args = p.parse_args(argv)
    path = args.config or default_config()
    if args.remove:
        print(remove(path))
        return 0
    uv = shutil.which("uv")
    if uv is None:
        print("uv is not on PATH: run the setup script first.")
        return 1
    print(install(path, entry(str(Path(uv).resolve()), BACKEND)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
