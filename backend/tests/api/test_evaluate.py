"""``/api/evaluate`` (B4): every sweep cell and every walk-forward window against ``/api/backtest``
(an independent route through the same engine), the trials of each set of rules, the luck check.
"""

from __future__ import annotations

import copy
import itertools
import math
import statistics
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_memory
from app.api.evaluate import sweep_warnings, walk_warnings, windows
from app.backtest import evaluation as stats
from app.backtest.market import YEAR_SECONDS
from app.backtest.metrics import Metrics, bar_returns
from tests.api.test_strategies import SMA_CROSS

LENGTH = ["indicators", 0, "params", "length"]


def _post(api: TestClient, path: str, **body: Any) -> Any:
    r = api.post(f"/api/evaluate/{path}", json={"symbol": "AAPL", "strategy": SMA_CROSS} | body)
    assert r.status_code == 200, r.text
    return r.json()


def _backtest(api: TestClient, strategy: dict[str, Any], **extra: Any) -> Any:
    r = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _length(n: float) -> dict[str, Any]:
    s = copy.deepcopy(SMA_CROSS)
    s["indicators"][0]["params"]["length"] = int(n)
    return s


def _same(a: dict[str, Any], b: dict[str, Any]) -> None:
    """Two metrics alike (a defined number to 1e-9)."""
    assert a.keys() == b.keys()
    for key, x in a.items():
        if x is None or b[key] is None:
            assert x == b[key], key
        else:
            assert x == pytest.approx(b[key], rel=1e-9, abs=1e-12), key


def test_the_numbers_a_sweep_may_move(api: TestClient) -> None:
    rows = api.post("/api/evaluate/numbers", json={"strategy": SMA_CROSS}).json()
    by = {r["what"]: r for r in rows}
    assert by["sma[0] length"]["path"] == LENGTH
    assert (by["sma[0] length"]["base"], by["sma[0] length"]["integer"]) == (20, True)
    assert by["max_trades"]["path"] == ["max_trades"]
    python = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    paths = [r["path"] for r in api.post("/api/evaluate/numbers", json={"strategy": python}).json()]
    assert ["params", "length"] in paths


def test_each_cell_of_a_sweep_is_its_backtest(api: TestClient) -> None:
    axis = {"path": LENGTH, "min": 10, "max": 30, "step": 5}
    body = _post(api, "sweep", axes=[axis], name="Cross")
    assert [c["values"] for c in body["cells"]] == [[10], [15], [20], [25], [30]]
    runs = [_backtest(api, _length(v)) for v in (10, 15, 20, 25, 30)]
    for cell, run in zip(body["cells"], runs, strict=True):
        _same(cell["metrics"], run["strategy"])
    sharpes = [r["strategy"]["sharpe"] for r in runs]
    assert body["best"] == int(np.argmax(sharpes))
    b = body["best"]
    near = [sharpes[i] for i in (b - 1, b + 1) if 0 <= i < len(sharpes)]
    assert body["neighbors"] == pytest.approx(statistics.fmean(near))
    assert 0 <= body["pbo"] <= 1
    _same(body["buy_and_hold"], runs[0]["buy_and_hold"])
    assert body["trials"] == 5  # the backtests after it ran the same configurations

    # The Deflated Sharpe from the best run's own equity, among the five.
    best = runs[b]
    years = (date.fromisoformat(best["time"][-1]) - date.fromisoformat(best["time"][0])).days
    per_year = (best["bars"] - 1) / (years * 86_400 / YEAR_SECONDS)
    m = stats.moments(bar_returns(np.array(best["equity"]), 100_000))
    dsr = stats.deflated_sharpe(m, 5, statistics.pvariance(sharpes) / per_year)
    assert body["deflated_sharpe"] == pytest.approx(dsr)

    idea = body["idea"]["idea"]
    assert (idea["source"], idea["split"], idea["trials"]) == ("sweep", None, 5)

    # QB3 (ADR 0146): the family against buy-and-hold, one row per cell, a cell's survival
    # by StepM, its p and q in range.
    family = body["family"]
    assert family["benchmark"] == "buy_and_hold"
    assert len(family["rows"]) == 5
    assert 1 <= family["tested"] <= 5  # the cells that traded alike count once
    assert family["survivors"] <= family["tested"]
    assert all(r is not None for r in family["rows"])
    assert family["spa_lower"] <= family["spa_consistent"] <= family["spa_upper"]
    for r in family["rows"]:
        assert 0 < r["p"] <= r["q"] <= 1
    assert idea["strategy"]["indicators"][0]["params"]["length"] == (10, 15, 20, 25, 30)[b]
    assert (idea["first"], idea["last"]) == (body["first"], body["last"])
    assert idea["name"] == "Cross, swept"
    assert idea["warnings"][0].startswith("All 5 points ran on the same bars")
    _same(idea["in_sample"]["strategy"], best["strategy"])
    listed = api.get("/api/ideas").json()
    assert [i["id"] for i in listed] == [body["idea"]["id"]]


def test_a_sweep_is_bounded(api: TestClient) -> None:
    def status(**body: Any) -> int:
        json = {"symbol": "AAPL", "strategy": SMA_CROSS} | body
        return api.post("/api/evaluate/sweep", json=json).status_code

    cap = {"path": ["max_trades"], "min": 1, "max": 20, "step": 1}
    assert status(axes=[{"path": LENGTH, "min": 2, "max": 22, "step": 1}, cap]) == 422  # 420
    assert status(axes=[{"path": ["nothing"], "min": 1, "max": 2, "step": 1}]) == 422
    assert status(axes=[{"path": LENGTH, "min": 0, "max": 2, "step": 1}]) == 422  # its range
    assert status(axes=[{"path": LENGTH, "min": 10, "max": 20, "step": 5}] * 2) == 422
    assert status(axes=[{"path": LENGTH, "min": 10, "max": 20, "step": 5}]) == 200
    # A step too small for a float: the count overflowed math.floor into a 500 (V4-6).
    assert status(axes=[{"path": LENGTH, "min": 2, "max": 20, "step": 1e-308}]) == 422


def test_a_sweep_beyond_the_memory_limit_is_refused(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 400 points on 250,000 5m bars took about 7 GB (V4-7): about 70 bytes a point and bar.
    monkeypatch.setitem(api.app.dependency_overrides, get_memory, lambda: 1e6)  # type: ignore[attr-defined]
    # 3 points on AAPL's 6,500 days: 1.4 MB
    axes = [{"path": LENGTH, "min": 10, "max": 20, "step": 5}]
    response = api.post(
        "/api/evaluate/sweep", json={"symbol": "AAPL", "strategy": SMA_CROSS, "axes": axes}
    )
    assert response.status_code == 422
    assert "3 points on" in response.json()["detail"]
    assert "fewer points or a shorter history" in response.json()["detail"]


@pytest.mark.parametrize(
    "path", ["/api/research/run", "/api/evaluate/sweep", "/api/evaluate/walk-forward",
             "/api/evaluate/luck"],
)  # fmt: skip
def test_a_replay_cursor_is_refused_where_it_would_be_ignored(api: TestClient, path: str) -> None:
    """V1a-9: these run on the whole history up to ``until``; only /backtest replays."""
    axes = [{"path": LENGTH, "min": 10, "max": 20, "step": 5}]  # a sweep needs them
    body = {"symbol": "AAPL", "strategy": SMA_CROSS, "axes": axes, "cursor": "2020-01-02"}
    r = api.post(path, json=body)
    assert r.status_code == 422
    assert "use until" in r.text


def test_a_sweep_where_no_point_has_the_metric_saves_no_idea(api: TestClient) -> None:
    """V1a-12: a rule that never trades has no Sharpe anywhere: no best point, and no idea."""
    never = copy.deepcopy(SMA_CROSS)
    never["long"]["entry"][0][0]["right"] = {"value": 1e9}  # the close never crosses it
    never["short"]["entry"][0][0]["right"] = {"value": 0}
    body = _post(
        api, "sweep", strategy=never, axes=[{"path": LENGTH, "min": 10, "max": 20, "step": 5}]
    )
    assert all(c["metrics"]["sharpe"] is None for c in body["cells"])
    assert (body["best"], body["idea"], body["deflated_sharpe"]) == (None, None, None)
    assert api.get("/api/ideas").json() == []


def _day_before(day: str) -> str:
    return str(date.fromisoformat(day) - timedelta(days=1))


def test_each_walk_forward_window_is_its_backtests(api: TestClient) -> None:
    body = _post(api, "walk-forward", name="Cross")
    assert [a["values"] for a in body["axes"]] == [[10, 15, 20, 25, 30]]  # 20 by -50 .. +50 %
    rows = body["windows"]
    assert len(rows) > 5
    w0 = rows[0]
    assert (date.fromisoformat(w0["first"]) - date.fromisoformat(w0["in_sample_first"])).days in (
        1095,
        1096,
        1097,
        1098,
    )  # three years, to the next bar
    for a, b in itertools.pairwise(rows):
        assert a["last"] < b["first"]  # one after the other
        assert b["in_sample_first"] > a["in_sample_first"]  # rolling

    # In sample: each point's backtest up to the day before the window, from the first bar; the
    # window traded the best one's rules out of sample, from the capital.
    inside = [
        _backtest(api, _length(v), until=_day_before(w0["first"]))["strategy"]
        for v in body["axes"][0]["values"]
    ]
    best = int(np.argmax([m["sharpe"] for m in inside]))
    assert w0["values"] == [body["axes"][0]["values"][best]]
    _same(w0["in_sample"], inside[best])
    outside = _backtest(api, _length(w0["values"][0]), start=w0["first"], until=w0["last"])
    _same(w0["out_of_sample"], outside["strategy"])
    _same(w0["buy_and_hold"], outside["buy_and_hold"])

    # Stitched: each window from the equity the one before left.
    n = len(outside["equity"])
    assert body["equity"][:n] == pytest.approx(outside["equity"])
    assert len(body["time"]) == len(body["equity"]) == len(body["buy_and_hold_equity"])
    assert body["time"][0] == w0["first"]
    s = body["strategy"]
    assert s["trades"] == sum(w["out_of_sample"]["trades"] for w in rows)
    assert s["total_return"] == pytest.approx(body["equity"][-1] / 100_000 - 1)
    growth = math.prod(1 + w["out_of_sample"]["total_return"] for w in rows)
    assert growth - 1 == pytest.approx(s["total_return"])
    assert body["trials"] == 5 * len(rows)  # every point of every window
    assert body["points"] == 5

    idea = body["idea"]["idea"]
    assert (idea["source"], idea["in_sample"], idea["trials"]) == (
        "walk_forward",
        None,
        5 * len(rows),
    )
    assert idea["split"]["split"] == w0["first"]
    assert idea["strategy"]["indicators"][0]["params"]["length"] == rows[-1]["values"][0]
    _same(idea["out_of_sample"]["strategy"], s)


def test_a_walk_forward_never_sees_the_bars_after_a_window(api: TestClient) -> None:
    full = _post(api, "walk-forward", anchored=True)
    cut = full["windows"][3]["last"]
    early = _post(api, "walk-forward", anchored=True, until=cut)
    assert early["windows"] == full["windows"][:4]
    n = len(early["equity"])
    assert early["equity"] == full["equity"][:n]
    assert all(
        w["in_sample_first"] == full["windows"][0]["in_sample_first"] for w in early["windows"]
    )


def test_walk_forward_windows_by_time() -> None:
    day = 86_400
    times = np.arange(0, int(5 * YEAR_SECONDS) + day, day, dtype=np.int64)  # five years of days
    spans = windows(times, 0, 3, 1, anchored=False)
    assert len(spans) == 2
    (f0, b0, e0), (f1, b1, e1) = spans
    assert (f0, e1) == (0, len(times))
    assert b0 == math.ceil(3 * YEAR_SECONDS / day)
    assert e0 == b1
    assert f1 == math.ceil(YEAR_SECONDS / day)  # rolling: three years before its split
    assert [s[0] for s in windows(times, 0, 3, 1, anchored=True)] == [0, 0]
    tail = times[: b1 + 1]  # one bar after the second split: it joins the first window
    assert windows(tail, 0, 3, 1, anchored=False) == [(0, b0, b1 + 1)]
    with pytest.raises(Exception, match="in sample"):
        windows(times, 0, 6, 1, anchored=False)
    # Two years of bars, three without, then two more: the second window's year in sample falls
    # in the gap, so it keeps the two bars before its split.
    two = times[: int(2 * YEAR_SECONDS) // day]
    gap = np.concatenate((two, two + int(5 * YEAR_SECONDS)))
    spans = windows(gap, 0, 1, 2, anchored=False)
    assert spans[1][0] == spans[1][1] - 2
    assert all(begin - first >= 2 and end - begin >= 2 for first, begin, end in spans)


def test_walk_forward_windows_start_on_a_sessions_first_bar() -> None:
    """V1a-7: on hourly bars whose sessions open at 18:00 UTC (futures, FX), a split by time falls
    inside a session; each out-of-sample span starts on the next session's first bar instead."""
    hour = 3_600
    times = np.arange(0, int(2 * YEAR_SECONDS), hour, dtype=np.int64)
    session = (times + 6 * hour) // 86_400
    raw = windows(times, 0, 0.5, 0.25, anchored=False)
    assert any(session[b] == session[b - 1] for _, b, _ in raw)  # the raw split: mid-session
    spans = windows(times, 0, 0.5, 0.25, anchored=False, session=session)
    assert len(spans) == len(raw)
    assert all(session[b] != session[b - 1] for _, b, _ in spans)
    assert all(a[2] == b[1] for a, b in itertools.pairwise(spans))


def test_the_bootstraps_compound_over_the_years_the_cagr_reads(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V1a-8: a bootstrap path equal to the run compounds to the run's CAGR over the years both
    bootstraps are given (one bar's length more than the first to the last bar)."""
    given: list[float] = []
    for name in ("bootstrap_bars", "bootstrap_trades"):
        real = getattr(stats, name)

        def spy(*args: Any, real: Any = real) -> Any:
            given.append(args[1])
            return real(*args)

        monkeypatch.setattr(stats, name, spy)
    _post(api, "luck")
    run = _backtest(api, SMA_CROSS)
    growth = run["equity"][-1] / 100_000
    assert len(given) == 2
    assert given[0] == given[1]
    assert (1 + run["strategy"]["cagr"]) ** given[0] == pytest.approx(growth, rel=1e-9)


def _m(**kw: Any) -> Metrics:
    base: dict[str, Any] = dict.fromkeys(Metrics.__dataclass_fields__, None)
    base |= {"net_profit": 0, "total_return": 0, "max_drawdown": 0, "max_drawdown_bars": 0}
    base |= {"trades": 10, "exposure": 0.5}
    return Metrics(**(base | kw))


def test_the_warnings_from_the_numbers() -> None:
    plain = sweep_warnings(9, 0.99, 9, 0.2, 1.0, 0.9)
    assert plain == ["All 9 points ran on the same bars, none held out: run a walk-forward."]
    worst = sweep_warnings(9, 0.4, 30, 0.8, 1.0, 0.3)
    assert "Deflated Sharpe is 40.00% after 30 trials" in worst[1]
    assert worst[2].startswith("PBO 80.00%")
    assert "a peak, not a plateau" in worst[3]
    assert walk_warnings(_m(cagr=0.1), _m(cagr=0.05), 0.8, 0.97, 10, 10) == []
    text = walk_warnings(_m(cagr=0.01), _m(cagr=0.05), 0.2, 0.5, 10, 2)
    assert [t.split(" ")[0] for t in text] == ["Only", "Out", "Out", "Its"]
    assert text[0] == "Only 2 trades out of sample: too few to judge it."  # the counted ones


def test_luck_and_skill(api: TestClient) -> None:
    body = _post(api, "luck")
    run = _backtest(api, SMA_CROSS)
    days = (date.fromisoformat(run["time"][-1]) - date.fromisoformat(run["time"][0])).days
    assert body["block_bars"] == round((run["bars"] - 1) / (days * 86_400 / YEAR_SECONDS) / 12)
    for name in ("by_trade", "by_bar"):
        r = body[name]
        assert r["draws"] == 1000
        for what in ("cagr", "total_return", "max_drawdown"):
            assert r[what]["p5"] <= r[what]["p50"] <= r[what]["p95"]
        assert 0 <= r["loss_share"] <= 1
    assert 0 < body["probabilistic_sharpe"] < 1
    m = stats.moments(bar_returns(np.array(run["equity"]), 100_000))
    assert body["probabilistic_sharpe"] == pytest.approx(stats.psr(m, 0.0))
    assert body["trials"] == 1
    assert body["deflated_sharpe"] == pytest.approx(body["probabilistic_sharpe"])  # one trial
    against = body["against_hold"]  # QB3: one strategy against buy-and-hold
    assert (against["benchmark"], len(against["rows"])) == ("buy_and_hold", 1)
    row = against["rows"][0]
    # One member: White's p is its own p when it beat the benchmark, else 1 (T = max(t, 0)).
    assert against["spa_upper"] == pytest.approx(row["p"] if (row["t"] or 0) > 0 else 1.0)
    assert _post(api, "luck") == body  # a fixed seed


def test_the_trials_of_each_set_of_rules(api: TestClient) -> None:
    def tried(strategy: dict[str, Any]) -> int:
        return _post(api, "luck", strategy=strategy)["trials"]

    _backtest(api, SMA_CROSS)
    assert tried(SMA_CROSS) == 1  # the backtest's own configuration
    r = api.post("/api/research/run", json={"symbol": "AAPL", "strategy": SMA_CROSS})
    variations = r.json()["variations"]
    assert tried(SMA_CROSS) == 1 + len(variations)
    assert tried(_length(30)) == 1 + len(variations)  # 20 by +50 %: a variation tried
    assert tried(_length(31)) == 2 + len(variations)  # the same rules, another number
    other = copy.deepcopy(SMA_CROSS) | {"description": "words do not count"}
    assert tried(other) == 2 + len(variations)
    shorted = copy.deepcopy(SMA_CROSS)
    shorted["short"] = {"entry": []}
    assert tried(shorted) == 1  # other rules
    weekly = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    assert tried(weekly) == 1
    assert _post(api, "luck", symbol="SPY")["trials"] == 1  # another symbol
