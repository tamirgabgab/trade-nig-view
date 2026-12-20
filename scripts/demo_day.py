"""The demo day (OP3, ADR 0210): the demo steps that need your real data, checked through the app.

Run on your machine while ChartLab runs (the desktop shortcut or ``scripts/dev``), with
``scripts/demo-day``, or from ``backend/``::

    uv run python ../scripts/demo_day.py

Each check names its steps of ``HANDOFF.md`` and asks the app's own API at
``http://127.0.0.1:8000/api`` (no other host); it prints PASS or FAIL with a short reason. The
report is saved to ``data/demo-day.txt`` (not in git), to paste into a Claude session: a reason
holds counts, dates, the universe's symbols and ratios, never an amount of yours, a holding or a
key. Nothing is written in the app.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

from app.tools.catalog import NotRunningError, Send
from app.tools.http import NOT_RUNNING, sender

OUT = Path(__file__).resolve().parents[1] / "data" / "demo-day.txt"


class Fail(Exception):  # noqa: N818 - a check's verdict, not an error of the script
    """A check's FAIL, with its reason."""


class Api:
    """GET and POST on the app's API; an HTTP error is a FAIL with its status and title only."""

    def __init__(self, send: Send) -> None:
        self._send = send

    def get(self, path: str) -> Any:  # noqa: ANN401 - JSON
        return self._call("GET", path, None)

    def post(self, path: str, body: dict[str, Any]) -> Any:  # noqa: ANN401 - JSON
        return self._call("POST", path, body)

    def _call(self, method: str, path: str, body: dict[str, Any] | None) -> Any:  # noqa: ANN401
        status, answer = self._send(method, path, body)
        if status >= 400:  # noqa: PLR2004 - HTTP's error range
            title = (
                cast("dict[str, Any]", answer).get("title", "") if isinstance(answer, dict) else ""
            )
            raise Fail(f"{method} {path.split('?', maxsplit=1)[0]}: HTTP {status} {title}".rstrip())
        return answer


@dataclass(frozen=True)
class Check:
    """One check: ``steps`` as HANDOFF numbers them (``"1558 [XY17]"``); ``run`` returns the reason
    of a PASS or raises :class:`Fail`."""

    steps: str
    title: str
    run: Callable[[Api], str]


def need(ok: bool, reason: str) -> None:
    """A FAIL with ``reason`` unless ``ok``."""
    if not ok:
        raise Fail(reason)


def q(value: str) -> str:
    """A query value."""
    return quote(value, safe="")


CHECKS: list[Check] = []


def run(checks: list[Check], api: Api) -> list[str]:
    """One line per check, in order: ``PASS``/``FAIL``, its steps, its title and the reason."""
    lines: list[str] = []
    for check in checks:
        started = time.monotonic()
        try:
            verdict, reason = "PASS", check.run(api)
        except Fail as fail:
            verdict, reason = "FAIL", str(fail)
        except NotRunningError:
            raise
        except Exception as error:
            verdict, reason = "FAIL", f"the check stopped: {type(error).__name__}"
        took = time.monotonic() - started
        lines.append(f"{verdict}  {check.steps}  {check.title}: {reason} ({took:.0f} s)")
    return lines


def main() -> int:
    api = Api(sender())
    try:
        lines = run(CHECKS, api)
    except NotRunningError:
        print(NOT_RUNNING)
        return 2
    failed = sum(line.startswith("FAIL") for line in lines)
    lines.append(f"\n{len(lines) - failed} PASS, {failed} FAIL of {len(lines)} checks.")
    lines.append(
        "Paste this report into the Claude session. The steps for your eye are in HANDOFF.md's "
        "pending demo."
    )
    text = "\n".join(lines)
    print(text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"Saved to {OUT}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
