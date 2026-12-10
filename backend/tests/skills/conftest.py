"""The Claude skills' scripts (DT15, ADR 0136) loaded from ``.claude/skills`` for the tests: each
skill's module, the shared helper, and its one HTTP function routed to the app's own
``TestClient`` (no socket)."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import ModuleType
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis import trade_plan as tp
from app.api import agents as agents_api
from app.config import REPO_ROOT
from app.data.bar_service import BarService
from app.models.bars import Interval
from tests.api.conftest import e2e_client  # noqa: F401  # pyright: ignore[reportUnusedImport] - the e2e universe

SKILLS_DIR = REPO_ROOT / ".claude" / "skills"
sys.path.insert(0, str(SKILLS_DIR / "chartlab-common"))
import chartlab_api as ca  # noqa: E402

SKILLS = sorted(p.parent.name for p in SKILLS_DIR.glob("chartlab-*/run.py"))
#: 11:12:30 in New York on the e2e data's last day (as the desk's tests).
NOW = datetime(2026, 11, 20, 16, 12, 30, tzinfo=UTC)


def load(name: str) -> ModuleType:
    """A skill's ``run.py`` as a module of its own."""
    spec = importlib.util.spec_from_file_location(
        f"skill_{name.replace('-', '_')}", SKILLS_DIR / name / "run.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass
class Wire:
    """What crossed the skill's one HTTP function: each request and the app's answer."""

    calls: list[tuple[str, str, Any]] = field(default_factory=list[tuple[str, str, Any]])
    answers: list[Any] = field(default_factory=list[Any])


def through(client: TestClient, wire: Wire) -> Callable[[str, str, Any], tuple[int, Any]]:
    def send(method: str, url: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        assert url.startswith(ca.BASE)
        response = client.request(method, "/api" + url.removeprefix(ca.BASE), json=body)
        answer = response.json() if response.content else None
        wire.calls.append((method, url.removeprefix(ca.BASE), body))
        wire.answers.append(answer)
        return response.status_code, answer

    return send


@dataclass
class Ran:
    code: int
    out: str
    wire: Wire


@pytest.fixture
def skill(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Callable[..., Ran]:
    """``skill(client, name, *argv, now=...)``: run a skill's ``main`` against the app."""

    def run(client: TestClient, name: str, *argv: str, now: float | None = None) -> Ran:
        wire = Wire()
        monkeypatch.setattr(ca, "SEND", [through(client, wire)])
        if now is not None:
            monkeypatch.setattr(ca, "NOW", [lambda: now])
        capsys.readouterr()
        code = load(name).main(list(argv))
        return Ran(code, capsys.readouterr().out, wire)

    return run


def openapi() -> dict[str, Any]:
    return json.loads((REPO_ROOT / "frontend" / "src" / "api" / "openapi.json").read_text("utf-8"))


@pytest.fixture
def api(e2e_client: TestClient) -> TestClient:  # noqa: F811 - the imported fixture
    app = cast(FastAPI, e2e_client.app)
    app.dependency_overrides[agents_api.clock] = lambda: NOW
    service = cast(BarService, app.state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)  # the cache a fresh price reads
    return e2e_client


@pytest.fixture
def few(monkeypatch: pytest.MonkeyPatch) -> None:
    """The e2e intraday files are short: fewer paths suffice (as ``test_session_clock``)."""
    monkeypatch.setattr(tp, "MIN_PATHS", 20)
    monkeypatch.setattr(tp, "MIN_RECENT", 5)
