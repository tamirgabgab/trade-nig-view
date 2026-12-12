"""The paper accounts' entries and exits of one symbol for the chart's markers (LP2): the fills of
its journal only, an exit coloured by its entry, a fill not taken left out."""

from __future__ import annotations

from app.agent.journal import JournalRow
from app.api.accounts import paper_fills


def fill(
    seq: int, action: str, side: int, price: float, *, symbol: str = "AAPL",
    strategy: str = "s1", units: float = 10.0,
) -> JournalRow:  # fmt: skip
    return JournalRow(
        seq=seq, kind="fill", bar_time=1_000 * seq, strategy=strategy, symbol=symbol,
        action=action, side=side, units=units, price=price,
    )  # fmt: skip


def test_the_fills_of_the_symbol_with_each_exits_outcome() -> None:
    rows = [
        JournalRow(seq=1, kind="run", known_at=1),
        fill(2, "entry", 1, 100.0),
        fill(3, "entry", -1, 50.0, symbol="MSFT"),
        fill(4, "exit", 1, 110.0),  # a long sold higher: a win
        fill(5, "entry", -1, 120.0, strategy="s2"),
        fill(6, "entry", 1, 105.0),
        fill(7, "exit", -1, 125.0, strategy="s2"),  # a short bought back higher: a loss
        fill(8, "exit", 1, 104.0, units=0.0),  # not taken
        JournalRow(seq=9, kind="order", symbol="AAPL", action="open", price=99.0),
    ]
    got = paper_fills(rows, "AAPL")
    assert [(f.seq, f.action, f.time, f.price, f.side, f.win) for f in got] == [
        (2, "entry", 2_000, 100.0, 1, None),
        (4, "exit", 4_000, 110.0, 1, True),
        (5, "entry", 5_000, 120.0, -1, None),
        (6, "entry", 6_000, 105.0, 1, None),
        (7, "exit", 7_000, 125.0, -1, False),
    ]


def test_an_exit_without_its_entry_has_no_outcome() -> None:
    (only,) = paper_fills([fill(4, "exit", 1, 110.0)], "AAPL")
    assert only.win is None


def test_a_fill_a_later_run_found_gone_is_left_out_and_a_late_one_takes_its_place() -> None:
    # The revised exit, written after a later entry.
    late = fill(9, "exit", 1, 108.0).model_copy(update={"bar_time": 4_000})
    rows = [
        fill(2, "entry", 1, 100.0),
        fill(4, "exit", 1, 95.0),  # gone: a revised bar changed it
        fill(6, "entry", 1, 105.0),
        JournalRow(seq=8, kind="run", known_at=8, detail={"gone": [4]}),
        late,
    ]
    got = paper_fills(rows, "AAPL")
    assert [(f.seq, f.win) for f in got] == [(2, None), (9, True), (6, None)]
