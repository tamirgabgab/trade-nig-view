"""The backtest's numbers do not move unnoticed (ADR 0331): the runs of ``tests/engine_runs.py``
against what was recorded of them, and against the engine's golden model on the same arguments."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

import pytest

from app.backtest import runs
from app.backtest.engine import CAPITAL, Run
from tests.engine_runs import RUNS, moved, numbers
from tests.golden.backtest_model import golden_run
from tests.golden.test_backtest_golden import assert_same_run

#: The exits each run is there for; together every one but a rule's own and the last bar's, which
#: ``test_lp8_unchanged.py`` and ``test_xy1_unchanged.py`` hold, and ruin's.
EXITS = {
    "day": {"session", "opposite"},
    "day_exits": {"stop", "target", "trailing", "break_even", "time"},
    "day_orders": {"stop", "target", "session"},
    "coin_day": {"stop", "target", "session"},
    "coin_swing": {"trailing", "opposite"},
    "position_orders": {"stop", "target", "opposite"},
}

type Ran = tuple[dict[str, dict[str, Any]], list[tuple[Any, Any, Run]]]


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory) -> Ran:
    """The runs' numbers, and every call of the engine with what it gave."""
    calls: list[tuple[Any, Any, Run]] = []
    engine = runs.run

    def watched(*args: Any, **kwargs: Any) -> Run:
        calls.append((args, kwargs, engine(*args, **kwargs)))
        return calls[-1][2]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(runs, "run", watched)
        return numbers(tmp_path_factory.mktemp("engine")), calls


def test_no_pinned_number_moved(ran: Ran) -> None:
    rows = "\n".join(moved(ran[0]))
    assert not rows, (
        f"The backtest's numbers moved:\n{rows}\n"
        "Not meant: fix the code. Meant: the user decides, with an ADR that holds this table "
        "(scripts/engine_snapshot.py prints it, and writes the new numbers with --write)."
    )


def test_the_smallest_move_is_a_row_of_its_run(ran: Ran) -> None:
    now = deepcopy(ran[0])
    now["day"]["equity"][-1] *= 1 + 1e-11
    now["coin_day"]["trades"].pop()
    del now["coin_swing"]["strategy"]["sharpe"]
    now["day_exits"]["strategy"]["a_later_rounds_field"] = 1.5  # no number moved
    _, _, *rows = moved(now)  # under a header of two lines
    places = [(row.split(" | ")[0], row.split(" | ")[-1].partition("[")[0]) for row in rows]
    assert places[:2] == [("| day", "equity"), ("| coin_day", "trades")]
    assert [row.endswith("-> gone |") for row in rows] == [False, False, True]


def test_the_golden_model_gives_the_same_runs(ran: Ran) -> None:
    assert len(ran[1]) == 2 * len(RUNS)  # each run, and its hindsight
    for args, kwargs, got in ran[1]:
        assert_same_run(got, golden_run(*args, **kwargs))


def test_each_run_takes_the_paths_it_is_there_for(ran: Ran) -> None:
    now, calls = ran
    for name, exits in EXITS.items():
        assert exits <= {trade["reason"] for trade in now[name]["trades"]}, name
        assert {trade["side"] for trade in now[name]["trades"]} == {"long", "short"}, name
    made = dict(zip(RUNS, calls[::2], strict=True))
    orders = now["day_orders"]["decisions"]
    assert min(orders["expired"], orders["cancelled"]) > 0
    in_parts = made["day_orders"][2]
    assert len(in_parts.executions) > 2 * len(in_parts.trades)
    for name in ("day_orders", "position_orders"):  # the size decides, not the cash there is
        opened = [fill for fill in made[name][2].executions if fill.opening]
        assert max(fill.units * fill.price for fill in opened) < 0.9 * CAPITAL, name
    assert any(fill.units % 1 for fill in made["coin_day"][2].executions)
    days = [datetime.fromtimestamp(t["entry_time"], UTC) for t in now["coin_day"]["trades"]]
    assert any(day.weekday() == 5 for day in days)  # a Saturday
    for name in ("coin_swing", "position_orders"):  # the interest: what the trades did not make
        made_by_trades = sum(trade["pnl"] for trade in now[name]["trades"])
        assert now[name]["strategy"]["net_profit"] > made_by_trades + 1
