"""The demo day (OP3, ADR 0210): ``scripts/demo_day.py``'s checks, run on a fake API."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT
from app.tools.catalog import NotRunningError


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("demo_day", REPO_ROOT / "scripts" / "demo_day.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses look their module up
    spec.loader.exec_module(module)
    return module


demo_day: Any = _module()


def _send(answers: Mapping[str, tuple[int, Any]]) -> Any:
    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        return answers.get(url.split("?", maxsplit=1)[0], (404, {"title": "Not Found"}))

    return send


def _health(api: Any) -> str:
    return str(api.get("/health")["status"])


def _short(api: Any) -> str:
    demo_day.need(False, "too few bars")
    return ""


def _error(api: Any) -> str:
    return str(api.get("/x?symbol=SPY"))


def _bug(api: Any) -> str:
    return {"a": "b"}["key 123456.78"]


def test_each_check_is_one_line_with_its_verdict() -> None:
    api = demo_day.Api(_send({"/health": (200, {"status": "ok"}), "/x": (500, {"title": "Oops"})}))
    checks = [
        demo_day.Check("1 [A1]", "health", _health),
        demo_day.Check("2 [A2]", "a need", _short),
        demo_day.Check("3 [A3]", "an error", _error),
        demo_day.Check("4 [A4]", "a bug", _bug),
    ]

    lines = demo_day.run(checks, api)

    assert [line.split(" (")[0] for line in lines] == [
        "PASS  1 [A1]  health: ok",
        "FAIL  2 [A2]  a need: too few bars",
        "FAIL  3 [A3]  an error: GET /x: HTTP 500 Oops",
        # A check's bug names its type only: its message may hold a value of yours.
        "FAIL  4 [A4]  a bug: the check stopped: KeyError",
    ]


def test_a_stopped_app_stops_the_run() -> None:
    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        raise NotRunningError("not running")

    check = demo_day.Check("1 [A1]", "health", _health)
    with pytest.raises(NotRunningError):
        demo_day.run([check], demo_day.Api(send))


def test_every_check_names_its_steps() -> None:
    for check in demo_day.CHECKS:
        number, _, tag = check.steps.partition(" ")
        assert number.replace(",", "").replace("-", "").isdigit(), check.steps
        assert tag.startswith("["), check.steps
        assert tag.endswith("]"), check.steps
