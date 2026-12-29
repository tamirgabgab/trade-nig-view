"""DH1: which known vulnerabilities open the nightly issue (``scripts/audit_deps.py``)."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT


@pytest.fixture(scope="module")
def audit() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "audit_deps", REPO_ROOT / "scripts" / "audit_deps.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["audit_deps"] = module
    spec.loader.exec_module(module)
    return module


PIP: dict[str, Any] = {
    "dependencies": [
        {"name": "sound", "version": "1.0", "vulns": []},
        {"name": "skipped", "skip_reason": "not on PyPI", "version": "0"},
        {"name": "holed", "version": "2.0", "vulns": [{"id": "PYSEC-1"}, {"id": "GHSA-2"}]},
    ]
}


def _rated(severity: str | None) -> Callable[[str], str | None]:
    def rated(_: str) -> str | None:
        return severity

    return rated


def _answer(report: dict[str, Any]) -> Callable[..., dict[str, Any]]:
    def answer(*_: object) -> dict[str, Any]:
        return report

    return answer


def _npm(**severities: str) -> dict[str, Any]:
    return {
        "vulnerabilities": {
            name: {"severity": s, "via": [{"url": f"https://advisory/{name}"}]}
            for name, s in severities.items()
        }
    }


def test_the_apps_libraries_count_at_any_severity(audit: ModuleType) -> None:
    found = audit.python(PIP, True, _rated("low"))
    assert [(f.package, f.name, f.counts) for f in found] == [
        ("holed 2.0", "PYSEC-1", True),
        ("holed 2.0", "GHSA-2", True),
    ]


def test_a_tool_counts_from_high_or_when_nobody_rated_it(audit: ModuleType) -> None:
    for severity, counts in (("low", False), ("moderate", False), ("high", True), (None, True)):
        found = audit.python(PIP, False, _rated(severity))
        assert [f.counts for f in found] == [counts, counts]
    assert audit.python(PIP, False, _rated("critical"))[0].counts


def test_a_record_without_a_severity_is_rated_by_its_github_alias(audit: ModuleType) -> None:
    found = {"id": "PYSEC-1", "aliases": ["CVE-1", "GHSA-1"]}
    report = {"dependencies": [{"name": "tool", "version": "1", "vulns": [found]}]}
    [one] = audit.python(report, False, {"GHSA-1": "moderate"}.get)
    assert (one.severity, one.counts) == ("moderate", False)


def test_a_library_of_another_system_is_checked_too(audit: ModuleType) -> None:
    listed = "# made by uv\nmcp==2.3.0\npywin32==311 ; sys_platform == 'win32'\n"
    assert audit.every_system(listed) == "# made by uv\nmcp==2.3.0\npywin32==311\n"


def test_npm_tells_the_pages_own_from_the_tools(audit: ModuleType) -> None:
    every = _npm(page="low", tool="low", builder="high")
    every["vulnerabilities"]["through"] = {"severity": "moderate", "via": ["tool"]}
    found = audit.javascript(every, _npm(page="low"))
    assert {f.package: (f.app, f.counts, f.name) for f in found} == {
        "page": (True, True, "https://advisory/page"),
        "tool": (False, False, "https://advisory/tool"),
        "builder": (False, True, "https://advisory/builder"),
        "through": (False, False, "tool"),
    }


def test_the_exit_says_found_none_or_not_checked(
    audit: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    clean: dict[str, Any] = {"dependencies": []}
    monkeypatch.setattr(audit, "_pip_audit", _answer(clean))
    monkeypatch.setattr(audit, "_json", _answer(_npm()))
    assert audit.main() == 0
    monkeypatch.setattr(audit, "_json", _answer(_npm(page="low")))
    assert audit.main() == 1
    assert "1 known, 1 to look at" in capsys.readouterr().out

    def broken(_groups: list[str]) -> dict[str, Any]:
        raise RuntimeError("no network")

    monkeypatch.setattr(audit, "_pip_audit", broken)
    assert audit.main() == 2
    assert "Not checked: no network" in capsys.readouterr().out
