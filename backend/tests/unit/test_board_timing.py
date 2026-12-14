"""NT6's timing (ADR 0169): the live board only copies what the watchers' check computed. NT2's
1,000 pairs on 1m bars, checked with a new closed bar each, with and without the board: its extra
time stays within a written budget on CI's ubuntu runner, and every pair has its row."""

from __future__ import annotations

import time
from pathlib import Path
from typing import cast

from app.data.alerts import AlertService
from app.data.bar_service import BarService
from app.data.board import BoardService, BoardStore, TelegramState
from app.errors import ChartLabError
from app.models.settings import Notifications
from app.storage.documents import DocumentStore
from tests.unit.test_watchers_timing import (
    N_SYMBOLS,
    N_WATCHERS,
    RULES,
    START,
    Minutes,
    _watch,  # pyright: ignore[reportPrivateUsage]
)

#: The board's extra time on a check of the 1,000 pairs: about 0.3 s on a laptop (the rows, ATR
#: 14 where a row compares prices, one write to app.db); CI's runners are slower.
BUDGET_S = 1.0


def _timed(tmp_path: Path, board: bool) -> tuple[float, BoardService | None]:
    clock = [float(START + 60 * 7000 + 5)]
    symbols = [f"S{i:03d}" for i in range(N_SYMBOLS)]
    tmp_path.mkdir(parents=True, exist_ok=True)
    rows = (
        BoardService(
            BoardStore(tmp_path / "app.db"),
            None,
            resolve=lambda _: None,
            telegram=lambda: TelegramState(state="ok"),
            price_s=lambda: 2.0,
        )
        if board
        else None
    )
    service = AlertService(
        DocumentStore(tmp_path / "app.db", "alerts", ChartLabError),
        cast(BarService, Minutes(clock)),
        None,
        clock=lambda: clock[0],
        notifications=Notifications,
        scope=lambda _: symbols,
        board=rows,
    )
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    for i, rule in enumerate(RULES):
        _watch(service, i, rule)
    service._check()  # pyright: ignore[reportPrivateUsage]  # the first takes the states
    clock[0] += 60  # one new closed bar each
    began = time.perf_counter()
    service._check()  # pyright: ignore[reportPrivateUsage]
    took = time.perf_counter() - began
    service.stop()
    return took, rows


def test_the_board_adds_little_to_a_check_of_a_thousand_pairs(tmp_path: Path) -> None:
    plain = min(_timed(tmp_path / f"plain{k}", False)[0] for k in range(2))
    runs = [_timed(tmp_path / f"board{k}", True) for k in range(2)]
    with_board = min(t for t, _ in runs)
    board = runs[-1][1]
    assert board is not None
    rows = board.snapshot().rows
    assert len(rows) == N_SYMBOLS * N_WATCHERS
    assert all(r.state != "no_data" and r.conditions for r in rows)
    extra = with_board - plain
    print(f"plain {plain:.3f} s, with the board {with_board:.3f} s")
    assert extra < BUDGET_S, f"the board added {extra:.2f} s ({plain:.2f} s without it)"
    for _, b in runs:
        assert b is not None
        b.close()
