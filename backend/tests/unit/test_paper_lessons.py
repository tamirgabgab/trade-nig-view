"""The paper trades' lessons by strategy (LP4, ADR 0153), on journals written by hand."""

from __future__ import annotations

from typing import Any

import pytest

from app.agent.journal import JournalRow
from app.analysis.volatility import wilson
from app.api.accounts import paper_lessons, paper_trades
from app.models.lessons import PaperLessonsQuery


def fill(seq: int, action: str, t: int, price: float, **kw: Any) -> JournalRow:
    base: dict[str, Any] = {"strategy": "ema", "symbol": "AAPL", "side": 1, "units": 10}
    return JournalRow(
        seq=seq, kind="fill", action=action, bar_time=t, price=price, **{**base, **kw}
    )


A = [
    fill(1, "entry", 100, 100.0),
    fill(2, "entry", 100, 50.0, symbol="MSFT", side=-1),
    fill(3, "exit", 200, 110.0),  # ema AAPL long: +10 %
    fill(4, "entry", 100, 100.0, strategy="rsi"),
    fill(5, "exit", 300, 55.0, symbol="MSFT", side=-1),  # ema MSFT short: -10 %
    fill(6, "exit", 400, 95.0, strategy="rsi"),  # rsi: -5 %
    fill(7, "entry", 500, 20.0, strategy="rsi", units=0),  # not taken
    fill(8, "entry", 600, 30.0, strategy="rsi"),
    fill(9, "exit", 700, 40.0, strategy="rsi"),  # found gone below
    JournalRow(seq=10, kind="run", detail={"gone": [8, 9]}),
]
#: Another account running the same model: the same trade, counted once.
B = [fill(1, "entry", 100, 100.0), fill(2, "exit", 200, 110.0)]


def test_each_pair_of_a_strategy_on_a_symbol_is_a_trade() -> None:
    got = [
        (t.strategy, t.symbol, t.side, t.entry_time, t.exit_time, t.win) for t in paper_trades(A)
    ]
    assert got == [
        ("ema", "AAPL", 1, 100, 200, True),
        ("ema", "MSFT", -1, 100, 300, False),
        ("rsi", "AAPL", 1, 100, 400, False),
    ]
    assert [t.ret for t in paper_trades(A)] == pytest.approx([0.1, -0.1, -0.05], rel=1e-12)


def test_the_table_by_strategy_by_hand() -> None:
    got = paper_lessons([A, B], PaperLessonsQuery(min_tag=1, draws=200))
    assert got.trades == 3  # B's trade is A's
    ema, rsi = got.strategies
    assert (ema.strategy, ema.count, rsi.strategy, rsi.count) == ("ema", 2, "rsi", 1)
    assert ema.tagged is not None
    assert (ema.tagged.hits, ema.tagged.sided, ema.tagged.hit) == (1, 2, 0.5)
    assert (ema.tagged.low, ema.tagged.high) == pytest.approx(wilson(1, 2, 1.959963984540054))
    assert ema.tagged.mean == pytest.approx(0.0, abs=1e-15)
    assert ema.tagged.total == pytest.approx(0.0, abs=1e-15)
    assert ema.other is not None
    assert (ema.other.count, ema.other.hits, ema.other.mean) == (1, 0, pytest.approx(-0.05))
    assert ema.p is not None
    assert ema.p == rsi.p  # two strategies: each is the other's rest


def test_under_the_minimum_a_strategy_is_too_few() -> None:
    (ema, rsi) = paper_lessons([A], PaperLessonsQuery()).strategies  # the default: 5
    assert (ema.tagged, ema.p, rsi.tagged, rsi.p) == (None, None, None, None)


def test_no_account_no_trade() -> None:
    got = paper_lessons([], PaperLessonsQuery())
    assert (got.trades, got.strategies) == (0, [])
