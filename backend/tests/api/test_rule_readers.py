"""One rule, every reader (LK16): random watchers of LK7's gates and LK11's memories, checked bar by
bar as they close on the e2e universe. On each bar the check's own verdict (read on its tail), the
Watch board, the Logic analyzer, the Phase plane and the Schematic (read on the whole history) say
the same, and the rule fires exactly on the bars the Logic analyzer marks.

A few rules run each time; more by hand: ``FIRST_RULE=1000 RULES=80 pytest
tests/api/test_rule_readers.py`` (LK16 ran some 400)."""

from __future__ import annotations

import os
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.backtest.market import close_times
from app.data.alerts import AlertService, WatcherRule
from app.data.bar_service import BarService
from app.models.bars import Interval
from tests.api.test_lanes import at, clock, service, watcher
from tests.api.test_plane import shaded
from tests.api.test_watchers import _check  # pyright: ignore[reportPrivateUsage]

__all__ = ["at", "clock", "service"]  # its fixtures

RULES = int(os.environ.get("RULES", "6"))
FIRST = int(os.environ.get("FIRST_RULE", "0"))
BARS = 4  # each rule is checked on
WINDOW = 300  # the bars the drawings are read on

INDICATORS = [
    {"id": "sma", "params": {"length": 20}},
    {"id": "rsi"},
    {"id": "macd"},
    {"id": "bb"},
    {"id": "sma", "params": {"length": 10}, "interval": "1W"},
    {"id": "supertrend"},
    {"id": "ema", "params": {"length": 50}},
]  # fmt: skip
#: Sides that share a scale, each with numbers it is compared with.
PRICES: list[dict[str, Any]] = [
    {"field": "price"}, {"field": "price", "ago": 3}, {"indicator": 0, "output": "ma"},
    {"indicator": 3, "output": "upper"}, {"indicator": 3, "output": "lower"},
    {"indicator": 4, "output": "ma"}, {"indicator": 6, "output": "ma", "ago": 1},
    {"expr": "highest(high, 10)"}, {"expr": "highest_since(cross_above(close, sma(20)), high)"},
    {"expr": "value_when(rsi(14) < 40, close)"}, {"expr": "if(close > open, high, low)"},
]  # fmt: skip
NUMBERS: list[tuple[dict[str, Any], float, float]] = [
    ({"field": "change_pct"}, 0.0, 1.0), ({"field": "gap_pct"}, 0.0, 0.5),
    ({"field": "volume_ratio"}, 1.0, 0.3), ({"field": "from_high_52w_pct"}, -10.0, 8.0),
    ({"field": "from_low_52w_pct"}, 20.0, 15.0), ({"field": "atr_pct"}, 2.0, 0.6),
    ({"field": "volatility_percentile"}, 50.0, 20.0), ({"field": "regime"}, 0.0, 0.5),
    ({"field": "age_days"}, 3.0, 1.0),
    ({"indicator": 1, "output": "rsi"}, 50.0, 8.0), ({"indicator": 2, "output": "macd"}, 0.0, 0.3),
    ({"expr": "bars_since(cross_above(close, sma(20)), 60)"}, 12.0, 8.0),
    ({"expr": "count(close > open, 10)"}, 5.0, 1.5), ({"expr": "zscore(close, 20)"}, 0.0, 0.8),
    ({"expr": "count_since(close > open, rsi(14) < 45)"}, 5.0, 4.0),
    ({"expr": "score(close > open, 2, rsi(14) > 50, 1.5, close > sma(50), -1)"}, 1.0, 1.0),
    ({"expr": "percentile_rank(close, 50)"}, 50.0, 25.0),
]  # fmt: skip
ATOMS = (
    "close > open", "rsi(14) < 45", "close > sma(20)", "cross_above(close, sma(10))",
    "cross_below(rsi(7), 50)", "zscore(close, 20) > 1", "volume > mean(volume, 20)",
    "adx(14).adx > 20", "pct(close, 1) < -1", "bb(20, 2).upper < high", "month > 6",
    "-rsi(14) < -60", "close > supertrend(10, 3).up",
)  # fmt: skip


def truth(rng: np.random.Generator, depth: int = 2) -> str:
    """A random true/false expression."""
    if depth == 0 or rng.random() < 0.15:
        return str(rng.choice(ATOMS))

    def c() -> str:
        return truth(rng, depth - 1)

    def n(lo: int, hi: int) -> int:
        return int(rng.integers(lo, hi + 1))

    kinds = (
        lambda: f"({c()}) and ({c()})", lambda: f"({c()}) or ({c()})", lambda: f"not ({c()})",
        lambda: f"at_least({n(1, 3)}, {c()}, {c()}, {c()})",
        lambda: f"score({c()}, 2, {c()}, -1.5, {c()}, 1) >= {rng.choice([0.5, 1, 1.5])}",
        lambda: f"schmitt(rsi(14), {n(35, 45)}, {n(50, 60)})",
        lambda: f"held({c()}, {n(2, 4)})", lambda: f"within({c()}, {n(2, 8)})",
        lambda: f"count({c()}, 10) >= {n(2, 8)}",
        lambda: f"bars_since({c()}, 40) < {n(3, 20)}",
        lambda: f"({c()}) then ({c()}) within {n(3, 20)}",
        lambda: f"({c()}) then ({c()}) within {n(2, 4)} to {n(5, 20)} while {c()}",
        lambda: f'latch({c()}, {c()}, 60, "{rng.choice(["reset", "set", "toggle"])}")',
        lambda: f"toggle({c()}, {c()}, 60)", lambda: f"value_when({c()}, {c()}, 50)",
        lambda: f"rose({c()})", lambda: f"fell({c()})", lambda: f"if({c()}, {c()}, {c()})",
        lambda: f"close > lowest_since({c()}, low, 80) * 1.03",
        lambda: f"count_since({c()}, {c()}, 60) > {n(1, 5)}",
    )  # fmt: skip
    return kinds[rng.integers(len(kinds))]()


def row(rng: np.random.Generator, daily: bool) -> dict[str, Any]:
    kind = rng.random()
    if kind < 0.45:
        return {"left": {"expr": truth(rng)}}
    if kind < 0.65:
        left, right = rng.choice(len(PRICES), 2, replace=False)
        op = str(rng.choice(["lt", "gt", "crosses_above", "crosses_below"]))
        return {"left": PRICES[left], "op": op, "right": PRICES[right]}
    numbers = [n for n in NUMBERS if daily or "field" not in n[0]]  # they are daily fields
    side, mid, spread = numbers[rng.integers(len(numbers))]
    on = round(float(mid + spread * rng.uniform(-1, 1)), 2)
    op = str(rng.choice(["lt", "gt", "crosses_above", "crosses_below"]))
    out: dict[str, Any] = {"left": side, "op": op, "right": {"value": on}}
    if side.get("field") == "regime":
        labels = [[-1.0], [0.0, 1.0], [1.0]][rng.integers(3)]
        return {**out, "op": "in", "right": {"values": labels}}
    if op in ("lt", "gt") and rng.random() < 0.4:
        off = on + (1 if op == "lt" else -1) * spread * rng.uniform(0.3, 1.5)
        out["until"] = round(float(off), 3)
    return out


def group(rng: np.random.Generator, daily: bool) -> dict[str, Any]:
    rows = [row(rng, daily) for _ in range(rng.integers(1, 5))]
    op = str(rng.choice(["and", "or", "xor", "at_least", "score"]))
    if op == "at_least":
        return {"op": op, "k": int(rng.integers(1, len(rows) + 1)), "rows": rows}
    if op == "score":
        weights = [round(float(rng.uniform(-1, 3)), 1) or 1.0 for _ in rows]
        weights[0] = abs(weights[0])
        most = sum(w for w in weights if w > 0)
        rows = [{**r, "weight": w} for r, w in zip(rows, weights, strict=True)]
        return {"op": op, "threshold": round(most * float(rng.uniform(0.2, 1)), 2) or 0.1,
                "rows": rows}  # fmt: skip
    return {"op": op, "rows": rows}


def rule(seed: int) -> tuple[dict[str, Any], str]:
    """A watcher's rule and its trigger; an even ``seed``'s on daily bars, an odd one's on 1h."""
    rng = np.random.default_rng(seed)
    daily = seed % 2 == 0
    groups = [group(rng, daily) for _ in range(rng.integers(1, 4))]
    return {
        "kind": "watcher",
        "interval": "1D" if daily else "1h",
        "filters": {"indicators": INDICATORS, "groups": groups},
        "hold_bars": int(rng.choice([1, 1, 2, 4])),
        "rearm_bars": int(rng.integers(1, 5)),
        "cooldown": int(rng.choice([0, 0, 3])),
        "adjusted": bool(rng.random() < 0.7),
    }, str(rng.choice(["every", "rearm"]))


def _valid(body: dict[str, Any]) -> bool:
    """A draw may be refused (its windows add up to too many bars)."""
    try:
        WatcherRule.model_validate(body)
    except ValidationError:
        return False
    return True


def post(client: TestClient, path: str, **body: Any) -> dict[str, Any]:
    got = client.post(path, json=body)
    assert got.status_code == 200, got.text
    return got.json()


def lanes(client: TestClient, of: dict[str, Any], since: int) -> tuple[list[Any], dict[str, Any]]:
    """Every lane, opened, and the last answer (its marks and its bars)."""
    opened: set[int] = set()
    shown: list[dict[str, Any]] = []
    while True:
        got = post(client, "/api/lanes", symbol="AAPL", of=of, start=since, end=4_000_000_000,
                   toggled=sorted(opened), skip=max(len(shown) - 1, 0))  # fmt: skip
        shown += got["lanes"][1 if shown else 0 :]
        folded = {x["id"] for x in shown[1:] if x["folds"] and not x["open"]}
        if folded:
            opened |= folded
            shown = []
        elif not got["more"]:
            return shown, got


@pytest.mark.usefixtures("at")
@pytest.mark.parametrize("seed", range(FIRST, FIRST + RULES))
def test_every_reader_says_what_the_check_said(
    e2e_client: TestClient, service: AlertService, clock: list[float], seed: int
) -> None:
    body, trigger = next(
        got for k in range(200) if _valid((got := rule(1000 * seed + 2 * k + seed % 2))[0])
    )  # fmt: skip
    interval, held = Interval(body["interval"]), body["hold_bars"] > 1
    real = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    result = real.get_bars("AAPL", interval, limit=10**9)
    closes = close_times(result.frame.time, interval, result.symbol)
    n = len(result.frame) - BARS
    start = int(np.random.default_rng(seed).integers(n // 2, n))
    clock[0] = float(closes[start]) + 60
    made = e2e_client.post(
        "/api/alerts", json={"symbol": "AAPL", "title": "r", "trigger": trigger, "rule": body}
    )
    assert made.status_code == 201, made.text
    of = watcher(made.json())
    fired = 0
    for k in range(start, start + BARS):
        clock[0] = float(closes[k]) + 60
        fired += len(_check(service))
        state = service.snapshot().alerts[0].states["AAPL"]
        (line,) = e2e_client.get("/api/board").json()["rows"]
        assert line["bar"] == int(result.frame.time[k])
        since = int(result.frame.time[max(k - WINDOW + 1, 0)])
        shown, got = lanes(e2e_client, of, since)
        last = got["closed"] - 1
        met = shown[0]["states"][: last + 1]
        now = {"1": True, "0": False, "-": None}[met[-1]]

        drawn = post(e2e_client, "/api/schematic", symbol="AAPL", of=of, start=since)
        whole = drawn["blocks"][drawn["root"]]
        # Its last block is the whole firing's: the rule's own goes into it.
        own = drawn["blocks"][whole["pins"][0]["block"]] if held else whole
        assert own["states"][: last + 1] == met
        blocks = {b["text"]: b["states"] for b in drawn["blocks"] if b["states"]}
        for lane in shown:
            if not lane["label"].startswith("at least"):  # a group's or an expression's alike
                assert blocks.get(lane["label"], lane["states"]) == lane["states"], lane["label"]

        plane = e2e_client.post("/api/plane", json={"symbol": "AAPL", "of": of, "bars": WINDOW})
        if plane.status_code == 200:  # it compares a number
            p = plane.json()
            assert p["met"] == met
            x, y = p["x"]["values"][-1], p["y"]["values"][-1]
            edge = x in p["x"]["lines"] or y in p["y"]["lines"]  # a point on it is in both sides
            if None not in (now, x, y) and not edge:
                assert shaded(p) is now

        assert now is None or (line["needed"] == 0) is now
        if whole["states"][last] != "-" and now is not None:
            assert state.met is (whole["states"][last] == "1")
        marks = [m["kind"] for m in got["marks"] if last - (k - start) < m["at"] <= last]
        assert "would" not in marks  # since it was made, each is in the log
        assert marks.count("fired") == fired
