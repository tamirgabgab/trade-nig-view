"""The hold-out split of the ideas (C3, ADR 0043): hand vectors, a property, and the warnings."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.backtest.engine import Trade
from app.backtest.holdout import decided, split, warnings
from app.backtest.metrics import Metrics
from app.backtest.runs import TooFewBarsError


def test_seventy_percent_of_the_bars_from_the_first_traded() -> None:
    days = np.arange(10)
    assert split(days, 0) == 7
    assert split(days, 2) == 2 + 8 * 70 // 100  # 70 % of the 8 bars from bar 2


def test_the_split_moves_on_to_a_new_day() -> None:
    days = np.array([1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5])  # intraday bars by session
    assert split(days, 0) == 10  # 70 % is bar 8, inside day 4: the out-of-sample starts on day 5


def test_each_side_needs_two_bars() -> None:
    with pytest.raises(TooFewBarsError, match="too few to hold out the last 30 %"):
        split(np.arange(3), 0)
    with pytest.raises(TooFewBarsError):
        split(np.array([1, 1, 1, 1, 1, 2]), 0)  # the split would leave one bar out


@given(st.lists(st.integers(1, 4), min_size=1, max_size=60), st.integers(0, 10))
def test_the_split_holds_whole_days_on_both_sides(runs: list[int], start: int) -> None:
    days = np.repeat(np.arange(len(runs)), runs)  # day d has runs[d] bars
    start = min(start, len(days))
    try:
        cut = split(days, start)
    except TooFewBarsError:
        return
    assert cut - start >= max(2, (len(days) - start) * 70 // 100)
    assert len(days) - cut >= 2
    assert days[cut] != days[cut - 1]


def _metrics(cagr: float | None, trades: int = 20, total: float = 0.0) -> Metrics:
    fields = {f.name: None for f in dataclasses.fields(Metrics)}
    return Metrics(**fields | {"cagr": cagr, "trades": trades, "total_return": total})  # type: ignore[arg-type]


def test_the_warnings_from_the_numbers() -> None:
    assert warnings(_metrics(0.10), _metrics(0.08), _metrics(0.05)) == []
    assert warnings(_metrics(0.10), _metrics(0.04, trades=3), _metrics(0.05)) == [
        "Only 3 trades out of sample: too few to judge it.",
        "Out of sample it earned less than half its in-sample annual return "
        "(4.00% against 10.00%).",
        "Out of sample it trailed buy-and-hold (4.00% against 5.00% a year).",
    ]
    ruin = warnings(_metrics(0.10), _metrics(None, total=-1.0), _metrics(0.05))
    assert ruin[0] == (
        "Out of sample it earned less than half its in-sample annual return "
        "(a ruin against 10.00%)."
    )
    assert warnings(_metrics(-0.02), _metrics(-0.03), _metrics(-0.05)) == []  # nothing to halve
    huge = _metrics(None, total=1e300)  # a CAGR too large for a float: no ruin
    assert warnings(_metrics(0.10), huge, _metrics(0.05)) == []
    assert warnings(_metrics(0.10), _metrics(0.08), huge) == [
        "Out of sample it trailed buy-and-hold (8.00% against beyond any number a year)."
    ]


def test_a_close_at_a_windows_end_does_not_count_among_the_decided_trades() -> None:
    def closed(reason: str) -> Trade:
        return Trade(1, 0, 1.0, 1, 1.0, reason, 1, 0.0, 0.0, None, 0.0, 0.0)

    reasons = ["exit", "end", "stop", "target", "time", "session", "ruin", "end", "reverse"]
    assert decided([closed(r) for r in reasons]) == 7
    assert decided([]) == 0
