"""NT8: every number in Phase NT's learn pages' worked examples, computed by the app's own code.

A page that quotes a number this file does not check is a page that can drift; each test names the
page it holds.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import agent_search, event_research, follow_up, watch
from app.analysis import setup_history as sh
from app.analysis.events import keep_episodes
from app.analysis.expr_eval import Context, compile_expression
from app.backtest.evaluation import fdr
from app.backtest.strategy import Level
from app.indicators.catalog import CATALOG
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval

# ------------------------------------------------------------ watchers.md, Worked example

F, T, U = 0, 1, -1
#: Bars 0 to 9: false, true, true, false, undecided, true, false, false, false, true.
VERDICTS = [F, T, T, F, U, T, F, F, F, T]


def _fires(trigger: watch.WatchTrigger, cooldown: int) -> list[int]:
    state = watch.WatchState(checked=0)
    _, fired = watch.step(VERDICTS, state, trigger=trigger, rearm_bars=3, cooldown=cooldown)
    return fired


def test_the_watchers_worked_example() -> None:
    assert _fires("rearm", 0) == [1, 9]  # bar 5's edge comes while disarmed
    assert _fires("every", 0) == [1, 5, 9]
    assert _fires("every", 4) == [1, 9]  # bar 5 is inside the cooldown (bar 4 counts, undecided)
    assert _fires("every", 3) == [1, 5, 9]


# ------------------------------------------------------------ follow-up.md, Worked example

COMMISSION = 0.05 / 100  # Settings > Backtests' default, a fill
HALF = 0.02 / 100  # the half spread assumed a side for a US symbol


def test_the_follow_ups_worked_example() -> None:
    entry, out = 100.0, 104.0
    up, down = follow_up.levels(
        entry, "long", Level(kind="percent", value=5), Level(kind="percent", value=10), math.nan
    )
    assert entry * math.exp(up) == pytest.approx(110.0)
    assert entry * math.exp(down) == pytest.approx(95.0)
    u = follow_up.unit(down, "long")
    assert u is not None
    assert u == pytest.approx(0.05)
    costs = sh.Costs(COMMISSION, 0.0)
    one = np.array([HALF])
    net = float(
        sh.net_r(np.array([entry]), np.array([out]), np.array([entry]), 1, costs, one, one)[0]
    )
    assert (round(entry * (1 + HALF), 2), round(out * (1 - HALF), 2)) == (100.02, 103.98)
    gross = (out - entry) / entry
    assert gross == pytest.approx(0.04)
    assert round(net * 100, 2) == 3.86
    assert round(gross / u, 2) == 0.80
    assert round(net / u, 2) == 0.77


# ------------------------------------------------------------ event-study.md, Worked example


def test_the_event_studys_worked_example() -> None:
    assert keep_episodes(np.array([3, 5, 8, 9, 14]), 5 - 1).tolist() == [3, 8, 14]
    # Three counted occurrences: AAPL and MSFT on one date, AAPL a week later.
    day = 20_514 * SECONDS_PER_DAY  # 2026-03-02
    keys = np.array([day, day, day + 7 * SECONDS_PER_DAY]) // SECONDS_PER_DAY
    net = np.array([0.02, 0.01, -0.01])
    excess = net - np.array([0.001, 0.002, 0.001])  # each symbol's baseline mean
    assert round(float(net.mean()) * 100, 2) == 0.67
    assert round(float(excess.mean()) * 100, 2) == 0.53  # the edge
    dates, means = event_research.clustered(keys, excess)
    assert len(dates) == 2  # two observations, not three
    assert np.round(means * 100, 2).tolist() == [1.35, -1.10]
    # The forward return: in at the next open, out at the close h bars on.
    frame = _frame([10.0, 10.5, 11.0, 11.5, 12.0], opens=[10.0, 10.2, 10.6, 11.2, 11.8])
    fwd = event_research.forward(frame, np.ones(5, dtype=np.bool_), 3, "long", sh.Costs())
    assert fwd.gross[0] == pytest.approx((11.5 - 10.2) / 10.2)
    assert round(float(fwd.gross[0]) * 100, 2) == 12.75
    assert not fwd.valid[2:].any()  # t + h past the last bar: an open window, not counted


# ------------------------------------------------------------ research-agent.md, Worked example


def test_the_research_agents_worked_example() -> None:
    # Two symbols, the same ten days: the last 30 % of the pooled bars is days 7 to 9.
    frames = [_frame([float(i + 1) for i in range(10)]) for _ in range(2)]
    assert agent_search.holdout_cut(frames, 30) == 7 * SECONDS_PER_DAY
    fold_of, purged = agent_search.purged_folds(20, 4, 2)
    assert fold_of.tolist() == [0] * 5 + [1] * 5 + [2] * 5 + [3] * 5
    assert np.flatnonzero(purged).tolist() == [3, 4, 8, 9, 13, 14]
    # q over every candidate this holdout has judged, the earlier runs' included.
    prior, new = [0.30, 0.40, 0.50, 0.60, 0.70, 0.80], [0.02, 0.20]
    alone = fdr(np.array(new))
    together = fdr(np.array(prior + new))[len(prior) :]
    assert np.round(alone, 3).tolist() == [0.04, 0.2]  # a finding at Settings' q* = 0.10
    assert np.round(together, 3).tolist() == [0.16, 0.8]  # not any more


# ------------------------------------------------------------ expression.md, Worked example

CLOSES = [10.0, 11.0, 12.0, 11.0, 13.0]


def _value(text: str) -> float:
    frame = _frame(CLOSES)
    ctx = Context(frame, lambda i, p: CATALOG[i].run(frame, p))
    return float(compile_expression(text, Interval.D1)(ctx)[-1])


def test_the_expressions_worked_example() -> None:
    assert _value("slope(close, 3)") == pytest.approx(0.5)
    assert _value("mean(close, 3)") == pytest.approx(12.0)
    assert round(_value("std(close, 3)"), 2) == 0.82
    assert round(_value("zscore(close, 3)"), 2) == 1.22
    assert _value("rising(close, 2)") == 1.0
    assert _value("cross_above(close, mean(close, 3))") == 1.0
    assert math.isnan(_value("close > lag(close, 5)"))  # five bars back is before the first
    assert _value("close > 12 or close > lag(close, 5)") == 1.0
    assert _value("close > 14 and close > lag(close, 5)") == 0.0
    assert math.isnan(_value("close > 12 and close > lag(close, 5)"))


def _frame(closes: list[float], opens: list[float] | None = None) -> BarFrame:
    n = len(closes)
    c = np.array(closes)
    o = c.copy() if opens is None else np.array(opens)
    return BarFrame(
        time=np.arange(n, dtype=np.int64) * SECONDS_PER_DAY,
        open=o,
        high=np.maximum(o, c),
        low=np.minimum(o, c),
        close=c,
        adj_close=c,
        volume=np.full(n, 1000.0),
    )
