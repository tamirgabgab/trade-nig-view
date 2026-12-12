"""The correlation break alert (QB5, ADR 0149) on a fake run: the first run arms it, a stock
newly broken fires once with its own symbol, a stock still broken (or short of BH) stays silent,
and one back inside fires again on its next break."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from pydantic import ValidationError

from app.data.alerts import AlertIn, AlertNotFoundError, AlertService, BreakCheck
from app.data.bar_service import BarService
from app.errors import ChartLabError
from app.storage.documents import DocumentStore

from .test_alerts import Bars, Clock, check, ny

HOUR = 3600.0


class Runs:
    """A stand-in for the relationships lab's stored run of watchlist ``W``."""

    def __init__(self) -> None:
        self.found: BreakCheck | None = None
        self.gone = False  # W deleted after the alert was made

    def __call__(self, name: str) -> BreakCheck | None:
        if name != "W" or self.gone:
            raise ChartLabError(f"No watchlist {name!r}")
        return self.found


def made(store: DocumentStore, clock: Clock, runs: Runs) -> AlertService:
    alerts = AlertService(store, cast("BarService", Bars()), None, clock=clock, breaks=runs)
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]  # the test checks itself
    return alerts


def rule(watchlist: str = "W") -> AlertIn:
    return AlertIn.model_validate(
        {
            "symbol": "W",
            "title": "Break in W",
            "trigger": "every",
            "rule": {"kind": "break", "watchlist": watchlist},
        }
    )


def test_a_break_fires_once_per_stock_and_again_after_it_heals(tmp_path: Path) -> None:
    store = DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)
    clock, runs = Clock(ny(20, 18)), Runs()
    alerts = made(store, clock, runs)
    alert = alerts.create(rule())
    assert alert.symbol == "*"

    def run(stamp: int, *broken: str, inside: frozenset[str] = frozenset()) -> list[str]:
        runs.found = BreakCheck(stamp, dict.fromkeys(broken, "(why)"), inside)
        clock.now += HOUR
        check(alerts)
        return [f.symbol for f in reversed(alerts.snapshot().log)]

    assert run(1, "AAA") == []  # the first run arms it: history never fires
    assert run(1, "AAA", "BBB") == []  # the same run: not read again
    assert run(2, "AAA", "BBB") == ["BBB"]  # newly broken
    assert run(3, "BBB") == ["BBB"]  # AAA short of BH (outside, or no range): still remembered
    assert run(4, "AAA", "BBB") == ["BBB"]  # so its return to a break stays silent
    assert run(5, "BBB", inside=frozenset({"AAA"})) == ["BBB"]  # AAA back inside
    assert run(6, "AAA", "BBB") == ["BBB", "AAA"]  # and broke again
    log = alerts.snapshot().log
    assert log[0].title == "Break in W: AAA (why)"
    assert alerts.snapshot().alerts[0].active  # every


def test_a_stock_taken_off_the_watchlist_is_forgotten(tmp_path: Path) -> None:
    """QB9's review: a broken stock removed from the watchlist was remembered for ever, so once
    added back it never rang again."""
    store = DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)
    clock, runs = Clock(ny(20, 18)), Runs()
    alerts = made(store, clock, runs)
    alerts.create(rule())

    def run(stamp: int, members: set[str], *broken: str) -> list[str]:
        runs.found = BreakCheck(stamp, dict.fromkeys(broken, "(why)"), members=frozenset(members))
        clock.now += HOUR
        check(alerts)
        return [f.symbol for f in reversed(alerts.snapshot().log)]

    assert run(1, {"AAA", "XXX"}) == []  # armed
    assert run(2, {"AAA", "XXX"}, "XXX") == ["XXX"]
    assert run(3, {"AAA"}) == ["XXX"]  # XXX off the watchlist: forgotten
    assert run(4, {"AAA", "XXX"}, "XXX") == ["XXX", "XXX"]  # back on it and broken: rings


def test_a_deleted_watchlist_leaves_a_note(tmp_path: Path) -> None:
    store = DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)
    clock, runs = Clock(ny(20, 18)), Runs()
    alerts = made(store, clock, runs)
    alerts.create(rule())
    runs.gone = True
    clock.now += HOUR
    check(alerts)
    assert alerts.snapshot().alerts[0].note == "No watchlist 'W'"


def test_an_unknown_watchlist_is_refused(tmp_path: Path) -> None:
    store = DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)
    alerts = made(store, Clock(ny(20, 18)), Runs())
    with pytest.raises(ChartLabError):
        alerts.create(rule("Nope"))


def test_a_break_alert_is_not_dated() -> None:
    with pytest.raises(ValidationError):
        AlertIn.model_validate(
            {
                "symbol": "W",
                "title": "t",
                "date": "2026-11-20",
                "rule": {"kind": "break", "watchlist": "W"},
            }
        )
