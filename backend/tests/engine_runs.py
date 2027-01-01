"""The runs of ``/api/backtest``, and of accounts, whose numbers are pinned (ADR 0331 and 0332).

The golden test holds the engine to a second model, so a change made to both passes it. These
numbers are recorded in ``fixtures/engine/<run>.json``: any change of them fails
``tests/api/test_engine_snapshot.py``. A round that moves them on purpose (the user's decision, with
an ADR) raises ``ENGINE_VERSION``, which an account that runs writes in its journal, and runs
``scripts/engine_snapshot.py``, which shows what moved before it writes.

The bars are the e2e data's, and a week of a coin's 5m bars of their own
(``fixtures/engine/bars``: a seeded random walk by ``generate.py``'s ``walk`` and ``ohlc``, eight
whole UTC days from Friday 2026-11-13, a weekend among them).
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterable
from dataclasses import asdict
from datetime import date
from itertools import zip_longest
from pathlib import Path
from typing import Any, get_args

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent.definition import AgentDefinition, Frozen, Weighting
from app.agent.runner import cursor_of, run_agent
from app.backtest.engine import ENGINE_VERSION
from app.backtest.strategy import RulesStrategy
from app.backtest.trend_portfolio import Rhythm
from app.main import create_app
from tests.conftest import IsolatedSettings
from tests.snapshots import near

FOLDER = Path(__file__).parent / "fixtures" / "engine"
E2E_DATA = Path(__file__).resolve().parents[2] / "frontend" / "e2e" / "data"
#: What is pinned of a response: its numbers, so that a field a round adds moves nothing here.
PINNED = ("trades", "equity", "decisions", "open_at_end", "strategy", "sides", "buy_and_hold",
          "hindsight")  # fmt: skip


def _atr(value: float) -> dict[str, Any]:
    return {"kind": "atr", "value": value}


def _cross(profile: str, fast: int, slow: int, **rest: Any) -> dict[str, Any]:
    """Long when a fast EMA crosses above a slow one, short when it crosses below."""

    def crosses(op: str) -> dict[str, Any]:
        sides = ({"indicator": i, "output": "ma"} for i in (0, 1))
        return {"entry": [[dict(zip(("left", "right"), sides, strict=True), op=op)]]}

    averages = [{"id": "ema", "params": {"length": n}} for n in (fast, slow)]
    sides = {"long": crosses("crosses_above"), "short": crosses("crosses_below")}
    return {"kind": "rules", "profile": profile, "indicators": averages} | sides | rest


RUNS: dict[str, dict[str, Any]] = {
    # Day: flat at each session's close, nothing opened in its last 15 minutes.
    "day": {"symbol": "AAPL", "interval": "5m", "strategy": _cross("day", 5, 13)},
    # Every exit but the targets in parts, and every cost that is typed.
    "day_exits": {
        "symbol": "AAPL",
        "interval": "5m",
        "strategy": _cross(
            "day",
            3,
            8,
            exits={
                "stop": _atr(1.5),
                "target": _atr(3),
                "trailing": _atr(2.5),
                "break_even": _atr(1),
                "time_stop_bars": 12,
            },
        ),
        "settings": {
            "per_unit": 0.005,
            "per_fill": 1,
            "slippage_bps": 2,
            "slippage_range_pct": 5,
            "borrow_pct": 8,
        },
    },
    # A limit order that waits, and a position closed in two parts, sized by its risk (a small
    # one: with a stop this near, more would buy with all the cash and the size would not be read).
    "day_orders": {
        "symbol": "AAPL",
        "interval": "5m",
        "strategy": _cross(
            "day",
            3,
            8,
            entry={"kind": "limit", "offset": _atr(0.5), "time_in_force": "bars", "bars": 3},
            exits={
                "stop": _atr(1.5),
                "target": _atr(1),
                "second_target": _atr(2.5),
                "first_share": 40,
            },
            sizing={"kind": "risk", "value": 0.1},
        ),
    },
    # A coin's Day: the session is the UTC day, weekends too, and its units are fractions.
    "coin_day": {
        "symbol": "BTC-USD",
        "interval": "5m",
        "strategy": _cross("day", 5, 13, exits={"stop": _atr(2), "target": _atr(4)}),
    },
    "coin_swing": {
        "symbol": "BTC-USD",
        "interval": "1h",
        "strategy": _cross("swing", 3, 8, exits={"trailing": _atr(2)}),
        "settings": {"borrow_pct": 8, "calc": {"risk_free_pct": 4, "cash_interest": True}},
    },
    # Daily bars from a date: a stop order, sized by the volatility forecast under a VaR cap.
    "position_orders": {
        "symbol": "AAPL",
        "interval": "1D",
        "start": "2024-01-02",
        "strategy": _cross(
            "position",
            5,
            20,
            entry={"kind": "stop", "offset": _atr(0.25), "time_in_force": "day"},
            exits={"stop": _atr(2), "target": _atr(3)},
            sizing={"kind": "volatility", "value": 15, "var_cap": 2},
        ),
        "settings": {"borrow_pct": 3, "calc": {"risk_free_pct": 4, "cash_interest": True}},
    },
}


#: The indicators the runs read: one whose numbers move, moves them under the same engine.
READS = frozenset({"ema", "atr"})
#: The engine's version the numbers were recorded in.
VERSION = FOLDER / "version.json"

#: Every way an account weighs its strategies, the first under every limit.
WEIGHTINGS: tuple[str, ...] = get_args(Weighting)


def _accounts() -> dict[str, dict[str, Any]]:
    """Two strategies, both on AAPL, in every weighting, and a trend portfolio (which has no
    weights or limits): each one's definition. HRP's is on two symbols: no two of this data are
    correlated, and the order of three in a tie is the processor's rounding (PHASE5_REVIEW, Open
    11); the golden test holds its order."""
    limits = {"max_exposure_pct": 45, "max_symbol_pct": 22, "max_positions": 3,
              "daily_loss_pct": 0.3, "kill_drawdown_pct": 4}  # fmt: skip
    base = {
        "profile": "position",
        "settings": {"cost_pct": 0.05, "calc": {"risk_free_pct": 4, "cash_interest": True}},
        "start": "2026-03-02",
    }
    out: dict[str, dict[str, Any]] = {}
    for w in WEIGHTINGS:
        traded = [("fast", ["AAPL", "SPY", "MSFT"], 60), ("slow", ["AAPL", "JPM"], 40)]
        if w == "hrp":
            traded = [("fast", ["AAPL", "SPY"], 60), ("slow", ["AAPL"], 40)]
        strategies = [
            {"strategy": s, "symbols": x, "weight": share if w == "fixed" else None}
            for s, x, share in traded
        ]
        out[f"account_{w}"] = base | {
            "strategies": strategies,
            "mode": "replay",
            "end": "2026-10-30",
            "weighting": w,
            "limits": limits if w == WEIGHTINGS[0] else None,
        }
    plan = {
        "way": "average",
        "symbols": ["AAPL", "SPY", "MSFT", "JPM"],
        "lines": [{"times": [21, 63, 126], "rhythm": r} for r in get_args(Rhythm)],
        "until": "2025-10-31",
        "record": "",
        "role": "risk",
        "passes": True,
        "robust": None,
    }
    shekels = {"capital": 360_000, "rate": 3.6, "rate_day": "2025-10-31", "portfolio": True}
    out["account_trend"] = base | {
        "strategies": [], "trend": plan, "mode": "forward", "account": shekels,
        "start": "2026-09-15",
    }  # fmt: skip
    return out


FROZEN = [
    Frozen(
        name=name, strategy=RulesStrategy.model_validate(strategy), data_until=date(2025, 10, 31)
    )
    for name, strategy in (
        ("fast", _cross("position", 3, 8, exits={"stop": _atr(2), "target": _atr(3)})),
        ("slow", _cross("position", 5, 20, exits={"trailing": _atr(3)})),
    )
]


def _account(app: FastAPI, body: dict[str, Any]) -> dict[str, Any]:
    """An account's events and numbers to the end of October 2026."""
    definition, s = AgentDefinition.model_validate(body), app.state
    ran = run_agent(
        definition, FROZEN if definition.strategies else [], cursor_of(date(2026, 10, 30)), False,
        s.bar_service, s.python_strategies, s.spread_profiles,
    )  # fmt: skip
    found = {
        "events": [e.model_dump(mode="json", exclude_defaults=True) for e in ran.events],
        "equity": ran.account.equity.tolist(),
        "strategy": asdict(ran.metrics),
        "buy_and_hold": asdict(ran.held_metrics),
    }
    return json.loads(json.dumps(found))  # as it is read back


def numbers(data: Path) -> dict[str, dict[str, Any]]:
    """What each run gives now, from an app of its own in the empty folder ``data``: offline, no
    ``.env``, never the user's data."""
    bars = data / "bars"
    shutil.copytree(E2E_DATA, bars)
    shutil.copy(FOLDER / "bars" / "BTC-USD.csv", bars / "5m")
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=data / "app",
        universe_file=bars / "universe.toml",
        fixtures_dir=bars,
        strategies_dir=data,
    )
    got: dict[str, dict[str, Any]] = {}
    app = create_app(settings)
    with TestClient(app) as client:
        for name, body in RUNS.items():
            response = client.post("/api/backtest", json=body)
            assert response.status_code == 200, f"{name}: {response.text}"
            whole = response.json()
            got[name] = {key: whole[key] for key in PINNED}
        for name, body in _accounts().items():
            got[name] = _account(app, body)
    return got


def recorded(name: str) -> dict[str, Any]:
    """The pinned numbers of ``name`` (empty: never recorded)."""
    path = FOLDER / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def recorded_version() -> int:
    return json.loads(VERSION.read_text(encoding="utf-8"))


def record(now: dict[str, dict[str, Any]]) -> None:
    for name, got in now.items():
        text = json.dumps(got, sort_keys=True, indent=1) + "\n"
        (FOLDER / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    VERSION.write_text(f"{ENGINE_VERSION}\n", encoding="utf-8", newline="\n")


def _first(got: Any, want: Any, at: str) -> str | None:
    """Where ``got`` first differs from the recorded ``want`` by more than ``near`` allows (None:
    nowhere). A field that was not recorded is no difference: a round may add one."""
    parts: Iterable[tuple[str, Any, Any]]
    if type(got) is type(want) is dict:
        parts = ((f"{at}.{key}", got.get(key, "gone"), want[key]) for key in want)
    elif type(got) is type(want) is list:
        pairs: Iterable[tuple[Any, Any]] = zip_longest(got, want)
        parts = ((f"{at}[{i}]", *pair) for i, pair in enumerate(pairs))
    else:
        return None if got == near(want) else f"{at}: {want!s:.40} -> {got!s:.40}"
    return next((found for name, g, w in parts if (found := _first(g, w, name))), None)


def _summary(run: dict[str, Any]) -> tuple[str, str, str]:
    if not run:
        return "none", "none", "none"
    net, last = run["strategy"]["net_profit"], run["equity"][-1]
    return str(len(run["events" if "events" in run else "trades"])), f"{net:,.2f}", f"{last:,.2f}"


def moved(now: dict[str, dict[str, Any]]) -> list[str]:
    """The Markdown table of the runs whose numbers are not the recorded ones, before -> after
    (empty: none moved)."""
    rows: list[str] = []
    for name, got in now.items():
        before = recorded(name)
        # As made: the trades or events first, they say more than the metrics that follow from them.
        keys = [key for key in {**got, **before} if key in before or not before]
        where = (_first(got.get(key, "gone"), before.get(key), key) for key in keys)
        if first := next(filter(None, where), None):
            cells = [f"{a} -> {b}" for a, b in zip(_summary(before), _summary(got), strict=True)]
            rows.append(f"| {' | '.join([name, *cells, first])} |")
    head = [
        "| Run | Trades or events | Net profit | Last equity | First difference |",
        "|---|---|---|---|---|",
    ]
    return head + rows if rows else []
