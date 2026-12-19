"""DEF13: Settings > Quant's calculation defaults keep today's values and enter the runs' keys."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from app.agent import ranking_board
from app.analysis import agent_space, breaks, factors, seasonality
from app.api import ranking_run, relations_run
from app.models.settings import AppSettings, Quant


def test_the_defaults_are_the_modules_constants() -> None:
    q = Quant()
    assert (q.seasonality_min_n, q.seasonality_turn_days) == (
        seasonality.MIN_N,
        seasonality.TURN_FIRST,
    )
    assert (q.break_min_rows, q.factor_min_days, q.factor_t) == (
        breaks.MIN_N,
        factors.MIN_DAYS,
        factors.SIGNIFICANT,
    )
    assert (q.agent_max_atoms, q.agent_pair_share / 100, q.board_bins) == (
        agent_space.MAX_ATOMS,
        agent_space.PAIR_SHARE,
        ranking_board.BINS,
    )


def test_a_break_needs_no_more_rows_than_its_history() -> None:
    with pytest.raises(ValidationError, match="break_min_rows"):
        Quant(break_min_rows=300, break_history=252)


def _relations(s: AppSettings) -> str:
    return relations_run.Params.of(s).key()


def _ranking(s: AppSettings) -> str:
    return ranking_run.Params(s).key()


@pytest.mark.parametrize(
    ("key", "field", "value"),
    [(_relations, "break_min_rows", 200), (_ranking, "board_bins", 20)],
)
def test_a_run_is_stale_when_its_field_changes(
    key: Callable[[AppSettings], str], field: str, value: int
) -> None:
    s = AppSettings()
    moved = s.model_copy(update={"quant": s.quant.model_copy(update={field: value})})
    assert key(s) != key(moved)
