"""Known vulnerabilities in the libraries ChartLab uses (DH1, ADR 0291), for the nightly run.

What the app itself runs (the backend's libraries with the MCP server's, and the page's) counts at
any severity; the development tools only from high up, or when nobody rated it. Python's come from
``pip-audit`` (the PyPI advisories; a tool's severity from OSV), JavaScript's from ``npm audit``.

Run from anywhere, with ``uv`` and ``npm``: ``python scripts/audit_deps.py``. Prints each one and
exits 1 when one counts, 2 when a check could not be made. It sends the libraries' names and
versions only. Standard library only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PIP_AUDIT = "pip-audit==2.10.1"
OSV = "https://api.osv.dev/v1/vulns/"
SERIOUS = {"high", "critical"}


@dataclass(frozen=True)
class Finding:
    package: str
    name: str  # the advisory
    severity: str | None  # None: not rated
    app: bool  # the app runs it (False: a development tool)

    @property
    def counts(self) -> bool:
        return self.app or self.severity is None or self.severity in SERIOUS


def python(report: dict[str, Any], app: bool, rated: Callable[[str], str | None]) -> list[Finding]:
    """What ``pip-audit --format json`` found; the app's need no severity. PyPI's own records rarely
    have one, so the same advisory's GitHub record is asked too."""

    def severity(found: dict[str, Any]) -> str | None:
        names = [found["id"], *(a for a in found.get("aliases", []) if a.startswith("GHSA-"))]
        return next((s for n in names if (s := rated(n)) is not None), None)

    return [
        Finding(f"{d['name']} {d['version']}", v["id"], None if app else severity(v), app)
        for d in report["dependencies"]
        for v in d.get("vulns", [])
    ]


def javascript(every: dict[str, Any], app: dict[str, Any]) -> list[Finding]:
    """What ``npm audit --json`` found, over all of them and over the page's own."""
    return [
        Finding(name, _advisory(v), v["severity"], name in app["vulnerabilities"])
        for name, v in every["vulnerabilities"].items()
    ]


def _advisory(found: dict[str, Any]) -> str:
    """Its first advisory's address, or the packages it comes through."""
    via = found["via"]
    return next((v["url"] for v in via if isinstance(v, dict)), ", ".join(map(str, via)))


def rated_by_osv(name: str) -> str | None:
    with urllib.request.urlopen(OSV + name, timeout=30) as answer:  # noqa: S310 - https, above
        severity = json.load(answer).get("database_specific", {}).get("severity")
    return None if severity is None else str(severity).lower()


def _json(command: list[str], folder: Path) -> dict[str, Any]:
    """The JSON a tool wrote; both tools exit 1 when they found something."""
    program = shutil.which(command[0]) or command[0]  # npm is npm.cmd on Windows
    done = subprocess.run(  # noqa: S603 - fixed commands
        [program, *command[1:]], cwd=ROOT / folder, capture_output=True, text=True, check=False
    )
    try:
        report = json.loads(done.stdout)
    except ValueError:
        report = {}
    if done.returncode not in (0, 1) or not ({"dependencies", "vulnerabilities"} & set(report)):
        raise RuntimeError(f"{' '.join(command[:3])} failed: {done.stderr.strip()[-500:]}")
    return report


def every_system(requirements: str) -> str:
    """The list without its conditions (``; sys_platform == 'win32'``): pip-audit skips a line that
    is not for the computer it runs on, and the nightly's is not the user's."""
    return "".join(f"{line.split(';')[0].strip()}\n" for line in requirements.splitlines())


def _pip_audit(groups: list[str]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as folder:
        listed = Path(folder) / "requirements.txt"
        export = ["uv", "export", "--quiet", "--no-emit-project", "--no-hashes", "--no-annotate"]
        done = subprocess.run(  # noqa: S603 - fixed commands
            [*export, *groups], cwd=ROOT / "backend", check=True, capture_output=True, text=True
        )
        listed.write_text(every_system(done.stdout), encoding="utf-8")
        audit = ["uvx", PIP_AUDIT, "--requirement", str(listed), "--no-deps", "--disable-pip"]
        return _json([*audit, "--format", "json"], Path("backend"))


def main() -> int:
    try:
        found = [
            *python(_pip_audit(["--no-dev", "--group", "mcp"]), True, rated_by_osv),
            *python(_pip_audit(["--only-group", "dev"]), False, rated_by_osv),
            *javascript(
                _json(["npm", "audit", "--json"], Path("frontend")),
                _json(["npm", "audit", "--omit=dev", "--json"], Path("frontend")),
            ),
        ]
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Not checked: {exc}")
        return 2
    for f in sorted(found, key=lambda f: (not f.counts, f.package)):
        where = "the app" if f.app else "a development tool"
        mark = "!!" if f.counts else "  "
        print(f"{mark} {f.package} ({where}, {f.severity or 'not rated'}): {f.name}")
    serious = sum(f.counts for f in found)
    print(f"{len(found)} known, {serious} to look at.")
    return 1 if serious else 0


if __name__ == "__main__":
    sys.exit(main())
