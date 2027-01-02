"""An account whose indicator or engine changes while it runs goes on, and says so (AG11, ADR
0332): a row of its journal with the version before and after, and the account's ``changes``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent import accounts as acc
from app.agent import runner
from app.agent.journal import Journal, JournalRow
from app.backtest.engine import ENGINE_VERSION
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import RulesStrategy
from app.indicators.catalog import CATALOG
from app.models.bars import Interval
from app.tools import catalog
from tests.api import test_accounts as live
from tests.api.test_accounts import WHY, Clock
from tests.api.test_strategies import SMA_CROSS
from tests.golden.harness import golden_frames

_at = live._at  # pyright: ignore[reportPrivateUsage]
_closes = live._closes  # pyright: ignore[reportPrivateUsage]
_journal = live._journal  # pyright: ignore[reportPrivateUsage]
_open = live._open  # pyright: ignore[reportPrivateUsage]
_service = live._service  # pyright: ignore[reportPrivateUsage]
_state = live._state  # pyright: ignore[reportPrivateUsage]
clock, model = live.clock, live.model  # the fixtures

CLOSES = _closes(date(2026, 11, 2), date(2026, 11, 20))
Step = Callable[[int], None]


@pytest.fixture
def account(api: TestClient, clock: Clock, model: str) -> str:
    return _open(api)["id"]


@pytest.fixture
def step(api: TestClient, clock: Clock, account: str) -> Step:
    """The account run to the close of session ``k``."""
    service = _service(api, clock)

    def to(k: int) -> None:
        clock.now = _at(CLOSES[k] + acc.FINAL_S)
        assert service.step().accounts == 1

    return to


def _changes(api: TestClient, account: str) -> list[dict[str, Any]]:
    [out] = [a for a in api.get("/api/accounts").json() if a["id"] == account]
    return out["changes"]


def _raise_sma(monkeypatch: pytest.MonkeyPatch, moves: bool) -> None:
    """The next version of the SMA; ``moves``: its numbers are others (5% above)."""
    old = CATALOG["sma"]

    def above(*args: Any) -> Any:
        return {k: 1.05 * v for k, v in old.compute(*args).items()}

    compute = above if moves else old.compute
    monkeypatch.setitem(CATALOG, "sma", replace(old, version=old.version + 1, compute=compute))


@pytest.mark.parametrize("moves", [False, True], ids=["same numbers", "other numbers"])
def test_an_account_goes_on_with_a_new_version_and_its_journal_says_so_once(
    api: TestClient, account: str, step: Step, monkeypatch: pytest.MonkeyPatch, moves: bool
) -> None:
    for k in range(10):
        step(k)
    before = _journal(api, account)
    runs = [r["detail"] for r in before if r["kind"] == "run"]
    assert runs[0]["versions"] == {"engine": ENGINE_VERSION, "sma": 1}
    assert not any("versions" in d for d in runs[1:])  # written where they change only
    assert _changes(api, account) == []
    hashed = _state(api).agents.get(account)[1]["frozen"]["hash"]

    _raise_sma(monkeypatch, moves)
    sma = {"name": "Simple Moving Average", "before": 1, "after": 2}
    waiting = {"wall": None, "moved": [sma], "gone": 0, "added": 0}
    assert _changes(api, account) == [waiting]  # its curve is the new one's already
    step(10)
    notes = api.get("/api/accounts/notes").json()["log"]
    assert all(n["kind"] != "summary" for n in notes)  # the past decided again is no late decision
    step(11)
    rows = _journal(api, account)[len(before) :]
    versions = [r for r in rows if r["kind"] == "version"]
    assert [r["detail"] for r in versions] == [{"id": "sma", "from": 1, "to": 2}]
    first, second = (r["detail"] for r in rows if r["kind"] == "run")
    assert first["versions"] == {"engine": ENGINE_VERSION, "sma": 2}
    assert "versions" not in second
    assert bool(first["gone"] or first["late"]) == moves
    assert _changes(api, account) == [
        waiting | {"wall": versions[0]["wall"], "gone": len(first["gone"]), "added": first["late"]}
    ]
    [out] = [a for a in api.get("/api/accounts").json() if a["id"] == account]
    assert out["status"] == "live"
    assert out["cursor"] == CLOSES[11]
    assert _state(api).agents.get(account)[1]["frozen"]["hash"] == hashed  # no version in it


def test_a_kill_switch_a_new_version_finds_in_the_past_is_said_with_its_day(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It stops the account, so it makes a note; its exits, of that day too, make none."""
    limits = {"kill_drawdown_pct": 1}
    body = {"profile": "position", "model": live.MODEL, "limits": limits}
    assert api.post("/api/accounts", json=body).status_code == 200
    service = _service(api, clock)
    for k in range(5):
        clock.now = _at(CLOSES[k] + acc.FINAL_S)
        service.step()
    seq = api.get("/api/accounts/notes").json()["seq"]
    _raise_sma(monkeypatch, moves=True)
    clock.now = _at(CLOSES[5] + acc.FINAL_S)
    service.step()
    [note] = api.get("/api/accounts/notes", params={"since": seq}).json()["log"]
    assert note["title"] == "Position account: kill switch"
    assert f"at a close of {_at(CLOSES[2]).date()}: each holding is sold" in note["body"]


def test_a_change_of_the_engine_is_the_accounts_too(
    api: TestClient, account: str, step: Step, monkeypatch: pytest.MonkeyPatch
) -> None:
    step(0)
    for module in (runner, acc):
        monkeypatch.setattr(module, "ENGINE_VERSION", ENGINE_VERSION + 1)
    _raise_sma(monkeypatch, moves=False)
    step(1)
    [change] = _changes(api, account)  # both in one run: one change
    assert {m["name"]: (m["before"], m["after"]) for m in change["moved"]} == {
        "The backtest engine": (ENGINE_VERSION, ENGINE_VERSION + 1),
        "Simple Moving Average": (1, 2),
    }


def test_an_account_from_before_takes_its_versions_from_its_next_run(
    api: TestClient, account: str, step: Step, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What it was computed with until then is not known: no change is said."""
    append = Journal.append

    def without(self: Journal, agent: str, rows: list[JournalRow], *rest: Any) -> None:
        for r in rows:
            (r.detail or {}).pop("versions", None)
        append(self, agent, rows, *rest)

    with monkeypatch.context() as before:
        before.setattr(Journal, "append", without)
        step(0)
    _raise_sma(monkeypatch, moves=True)
    assert _changes(api, account) == []
    step(1)
    rows = _journal(api, account)
    assert rows[-1]["detail"]["versions"] == {"engine": ENGINE_VERSION, "sma": 2}
    assert _changes(api, account) == []
    assert all(r["kind"] != "version" for r in rows)


def test_a_retired_accounts_curve_is_marked_when_its_computation_changes(
    api: TestClient, account: str, step: Step, monkeypatch: pytest.MonkeyPatch
) -> None:
    step(0)
    assert api.post(f"/api/accounts/{account}/retire", json=WHY).status_code == 200
    _raise_sma(monkeypatch, moves=True)
    assert [c["wall"] for c in _changes(api, account)] == [None]


def test_no_claude_tool_reads_the_changes(
    api: TestClient, account: str, step: Step, monkeypatch: pytest.MonkeyPatch
) -> None:
    step(0)
    _raise_sma(monkeypatch, moves=False)

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        r = api.request(method, f"/api{url}", json=body)
        return r.status_code, r.json()

    [row] = catalog.call("paper_accounts", {}, send)["answer"]
    assert row["name"]
    assert "changes" not in row


def test_what_an_account_reads() -> None:
    """An expression's own indicators are read with it, a prefix's reads are its source's, and the
    engine reads the ATR where a distance is one."""
    frame = golden_frames()["data/AAPL"]
    source = IndicatorSource(frame, Interval.D1, lambda _: frame, [])
    text = "rsi(length=14) > 50 and weekday > 1"
    source.prefix(300)("expr", None, {"expression": text})
    assert source.used == {"expr", "rsi", "calendar"}

    def strategy(**rest: Any) -> RulesStrategy:
        return RulesStrategy.model_validate(SMA_CROSS | rest)

    atr, percent = ({"kind": kind, "value": 2} for kind in ("atr", "percent"))
    assert strategy(exits={"trailing": atr}).reads_atr()
    assert strategy(entry={"kind": "limit", "offset": atr}).reads_atr()
    assert not strategy(exits={"stop": percent, "atr_length": 20}).reads_atr()
