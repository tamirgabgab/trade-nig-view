"""AG5 (ADR 0095): a forward record against its models' records on a synthetic market. A planted
edge stays in its band; an edge that disappears midway is caught below it. Each statistic says
what it needs and shows nothing below it ("not enough yet")."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import cast

import numpy as np
import pytest

from app.agent.accounts import FINAL_S
from app.agent.definition import AgentDefinition
from app.agent.evaluate import (
    MIN_RETURNS,
    BandOut,
    Candidate,
    annual,
    band_of,
    calibration_out,
    combined_record,
    compare_out,
    practice_out,
    rolling,
    sessions,
    sharpe_out,
    trades_out,
)
from app.agent.record import ModelRecord, RecordState
from app.agent.runner import AgentRun
from app.backtest.metrics import Metrics
from app.data.trading_calendar import nyse_hours
from app.models.bars import FloatArray, IntArray

MU, SD = 0.002, 0.01  # a planted edge: a daily Sharpe of 0.2, about 3.2 a year
COSTS = -0.0005  # what is left a day when the edge is gone: the costs
CAPITAL = 100_000.0
DEFINITION = AgentDefinition.model_validate(
    {"profile": "position", "strategies": [{"strategy": "M", "symbols": ["AAPL", "SPY"]}],
     "start": "2024-01-02", "mode": "forward"}
)  # fmt: skip


def _closes(n: int) -> IntArray:
    days, _, closes = nyse_hours()
    first = (date(2024, 1, 2) - date(1970, 1, 1)).days
    return closes[np.searchsorted(days, first) :][:n].astype(np.int64)


def _record(seed: int, n: int = 750) -> RecordState:
    r = np.random.default_rng(seed).normal(MU, SD, n)
    record = ModelRecord(
        days=list(range(n)), returns=r.tolist(), holdout_from=date(2023, 1, 3), exact=True
    )
    return RecordState(status="ready", record=record)


def _ran(r: FloatArray) -> AgentRun:
    times = _closes(len(r))
    equity = CAPITAL * np.cumprod(1 + r)
    account = SimpleNamespace(times=times, equity=equity)
    return cast(
        AgentRun,
        SimpleNamespace(
            account=account, capital=CAPITAL, held=equity, data_until=date(2023, 12, 29)
        ),
    )


def _state(r: FloatArray, record: RecordState) -> str | None:
    ran = _ran(r)
    now = datetime.fromtimestamp(int(ran.account.times[-1]) + FINAL_S, UTC)
    band, source = band_of(DEFINITION, ran, now, lambda _: record, None)
    assert source is not None
    assert band.status == "ready"
    return band.state


def test_a_planted_edge_stays_in_its_band() -> None:
    record = _record(0)
    below = 0
    for seed in range(1, 21):
        r = np.random.default_rng(seed).normal(MU, SD, 250)
        below += _state(r, record) == "below"
    # The simultaneous band: 5 % of the records a model makes cross it at some session; at the
    # last one, fewer. One in twenty at most here.
    assert below <= 1


def test_an_edge_that_disappears_midway_is_caught() -> None:
    """Half a year of the edge, then a year and a half of only its costs: inside at the turn,
    below at the end for most such records (the simultaneous band is wide early: it waits for
    evidence, it does not guess)."""
    record = _record(0)
    turned, caught = 0, 0
    for seed in range(1, 21):
        rng = np.random.default_rng(seed)
        before, after = rng.normal(MU, SD, 125), rng.normal(COSTS, SD, 375)
        turned += _state(before, record) == "below"
        caught += _state(np.concatenate([before, after]), record) == "below"
    assert turned == 0
    assert caught >= 15


def test_the_band_is_in_the_account_s_money_and_starts_at_its_capital() -> None:
    r = np.random.default_rng(5).normal(MU, SD, 30)
    ran = _ran(r)
    now = datetime.fromtimestamp(int(ran.account.times[-1]) + FINAL_S, UTC)
    rates = np.full(30, 3.5)
    band, _ = band_of(DEFINITION, ran, now, lambda _: _record(0), rates)
    assert len(band.p50) == 30
    assert band.returns == 750
    # each point is the growth after its session times the capital in shekels
    assert band.p5[0] < band.p50[0] < band.p95[0]
    assert band.p50[0] == pytest.approx(CAPITAL * 3.5 * (1 + MU), rel=0.05)
    assert all(lo <= p for lo, p in zip(band.lower, band.p5, strict=True))


def test_no_band_while_a_record_is_computing_or_failed() -> None:
    computing = RecordState(status="computing")
    got = combined_record([(_record(0), 50.0), (computing, 50.0)])
    assert isinstance(got, BandOut)
    assert got.status == "computing"
    band, source = band_of(
        DEFINITION, _ran(np.zeros(5)), datetime(2024, 2, 1, tzinfo=UTC), lambda _: computing, None
    )
    assert (band.status, source) == ("computing", None)
    failed = RecordState(status="failed", note="gone")
    band, _ = band_of(
        DEFINITION, _ran(np.zeros(5)), datetime(2024, 2, 1, tzinfo=UTC), lambda _: failed, None
    )
    assert (band.status, band.note) == ("failed", "gone")


def test_the_models_are_weighted_by_their_symbols() -> None:
    a = RecordState(
        status="ready",
        record=ModelRecord(
            days=[1, 2], returns=[0.01, 0.02], holdout_from=date(2024, 1, 1), exact=True
        ),
    )
    b = RecordState(
        status="ready",
        record=ModelRecord(
            days=[2, 3], returns=[0.04, 0.03], holdout_from=date(2024, 1, 1), exact=True
        ),
    )
    got = combined_record([(a, 25.0), (b, 75.0)])  # by their weights where both have a day
    assert isinstance(got, np.ndarray)
    np.testing.assert_allclose(got, [0.01, 0.25 * 0.02 + 0.75 * 0.04, 0.03], rtol=1e-12)


def test_only_final_sessions_count() -> None:
    closes = _closes(3)
    times = np.array([closes[0] - 3600, closes[0], closes[1] - 60, closes[2] - 60])
    equity = np.array([1.0, 2.0, 3.0, 4.0])
    at, values = sessions(times, equity, int(closes[1]))
    np.testing.assert_array_equal(at, closes[:2])
    np.testing.assert_array_equal(values, [2.0, 3.0])  # the third session is still open
    at, _ = sessions(times, equity, int(closes[1]) - 1)
    np.testing.assert_array_equal(at, closes[:1])


def test_not_enough_yet_below_each_threshold() -> None:
    r = np.random.default_rng(2).normal(MU, SD, MIN_RETURNS - 1)
    s = sharpe_out(r)
    assert (s.enough.have, s.enough.need, s.enough.ok, s.annual, s.psr) == (
        59,
        60,
        False,
        None,
        None,
    )
    s = sharpe_out(np.append(r, 0.01))
    assert s.enough.ok
    assert s.annual is not None
    assert 0 < (s.psr or 0) <= 1
    t = trades_out([0.01] * 19)
    assert (t.enough.ok, t.hit_rate) == (False, None)
    t = trades_out([0.02] * 15 + [-0.01] * 5)
    assert (t.hit_rate, t.average_win, t.average_loss) == (
        0.75,
        pytest.approx(2.0),
        pytest.approx(-1.0),
    )
    # 100 independent outcomes: 499 forecasts at a horizon of 5 are 99
    f, o = np.full(499, 0.6), np.ones(499)
    c = calibration_out([(f, o, 5)])
    assert (c.enough.have, c.enough.ok, c.brier) == (99, False, None)
    c = calibration_out([(np.full(500, 0.6), np.ones(500), 5)])
    assert c.enough.ok
    assert c.brier == pytest.approx(0.16)
    assert c.forecast[6] == pytest.approx(0.6)
    assert c.forecast[0] is None  # a bin under 10 forecasts is not shown


def _m(cagr: float) -> Metrics:
    return cast(Metrics, SimpleNamespace(cagr=cagr, total_return=cagr))


def test_practice_needs_five_sessions() -> None:
    four = [(_m(0.2), _m(0.1), _m(0.1))] * 4
    p = practice_out(four, None)
    assert (p.enough.ok, p.beat_hold, p.median_excess, p.p_value) == (False, 4, None, None)
    five = [*four, (_m(0.0), _m(0.3), _m(0.1))]
    p = practice_out(five, 3.0)
    assert (p.beat_hold, p.beat_strategy, p.forward_excess) == (4, 4, 3.0)
    assert p.median_excess == pytest.approx(10.0)
    assert p.p_value == pytest.approx(2 * 6 / 32)
    # A tie with buy-and-hold is neither a win nor a loss: 4 of 4
    tied = [*four, (_m(0.1), _m(0.3), _m(0.1))]
    assert practice_out(tied, None).p_value == pytest.approx(2 / 16)


def test_a_record_that_cannot_run_is_compared_with_its_reason() -> None:
    who = Candidate(id="b", name="B")
    c = compare_out(_closes(3), np.zeros(3), np.zeros(3), (who, "This agent has not run yet"), 0)
    assert (c.note, c.enough.ok, c.psr) == ("This agent has not run yet", False, None)


def test_the_rolling_sharpe_by_hand() -> None:
    r = np.random.default_rng(4).normal(0.001, 0.01, 70)
    got = rolling(r)
    assert len(got) == 8
    w = r[5:68]
    assert got[5] == pytest.approx(w.mean() / w.std(ddof=1) * np.sqrt(252), rel=1e-12)
    assert len(rolling(r[:62])) == 0


def test_an_equity_under_zero_is_minus_100_percent_a_year() -> None:
    assert annual(1.21, 2.0) == pytest.approx(0.1)
    assert annual(-0.05, 0.25) == -1.0  # not a complex root
