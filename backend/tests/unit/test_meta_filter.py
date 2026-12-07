"""AG6 (ADR 0097): the meta-label filter's walk. Weights, the spread and a trade passed on by hand;
no label from after a refit's window (purge and embargo) reaches it; the window's own trades do
not move its choice nor its lambdas; a planted edge beats the null and noise does not; the
features see no later bar, and a feature built from the future is caught."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.agent import meta_filter as mf
from app.agent.record import ModelWalk
from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.engine import Trade
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.signals import IndicatorSource
from app.data.cache.spread_cache import SpreadMark
from app.data.spread_profile import SPAN_S, daily
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval
from app.storage.documents import SCHEMA_VERSION, DocumentStore
from tests.golden.harness import check_no_lookahead

DAY = 86_400


def test_uniqueness_by_hand() -> None:
    start = np.array([0, 5, 20, 40, 40])
    end = np.array([10, 15, 30, 40, 40])  # two trades in one instant: a second each
    got = mf.uniqueness(start, end)
    np.testing.assert_allclose(got, [0.75, 0.75, 1.0, 0.5, 0.5], rtol=1e-12)


def test_the_spread_of_the_last_day_sampled_before() -> None:
    def mark(day: int, bps: float | None, span: int = SPAN_S) -> SpreadMark:
        return SpreadMark(0, day, 0, span, None, bps, None, None, 0)

    marks = [mark(10, 4.0), mark(10, 6.0), mark(10, None), mark(12, 3.0), mark(13, 9.0, span=5)]
    days, bps = daily(marks)
    assert days.tolist() == [10, 12]
    assert bps.tolist() == [5.0, 3.0]
    got = mf.spread_before(days, bps, np.array([9, 10, 11, 12, 13]))
    np.testing.assert_array_equal(got, [np.nan, np.nan, 5.0, 5.0, 3.0])  # the day itself: not yet
    assert np.isnan(mf.spread_before(days[:0], bps[:0], np.array([11]))).all()


def _trade(entry: int, exit_: int) -> Trade:
    return Trade(1, entry, 1.0, exit_, 1.0, "exit", exit_ - entry, 0.0, 0.0, None, 0.0, 0.0)


def test_a_trade_passed_on_is_flat_over_its_bars() -> None:
    equity = np.array([101.0, 103.0, 102.0, 106.0, 107.0, 105.0])  # bars 10 to 15
    g = equity / np.concatenate(([100.0], equity[:-1]))
    trades = [_trade(11, 13), _trade(13, 14), _trade(15, 15)]

    def flat(*passed: int) -> np.ndarray:
        return mf.flat(equity, 10, 100.0, trades, set(passed))

    def want(*zeroed: int) -> np.ndarray:
        h = g.copy()
        h[list(zeroed)] = 1.0
        return 100 * np.cumprod(h)

    np.testing.assert_array_equal(flat(), equity)
    # Bar 13 is the reversal's: the trade entering on it holds its close.
    np.testing.assert_allclose(flat(11), want(1, 2), rtol=1e-12)
    np.testing.assert_allclose(flat(13), want(3, 4), rtol=1e-12)
    np.testing.assert_allclose(flat(11, 13), want(1, 2, 3, 4), rtol=1e-12)
    np.testing.assert_allclose(flat(15), want(5), rtol=1e-12)  # in and out on one bar


# --- The walk ----------------------------------------------------------------------------------


def _rows(n: int, seed: int, edge: float) -> dict[str, Any]:
    """``n`` trades two days apart, each known five days after it starts; its win more likely
    the larger its first feature when ``edge`` > 0 (the second feature noise, the rest unknown)."""
    rng = np.random.default_rng(seed)
    raw = np.full((n, len(mf.FEATURES)), np.nan)
    raw[:, :2] = rng.uniform(size=(n, 2))
    p = 1 / (1 + np.exp(-edge * (raw[:, 0] - 0.5))) * 0.9 + 0.05 if edge else np.full(n, 0.45)
    win = rng.random(n) < p
    ret = np.where(win, rng.uniform(0.005, 0.03, n), -rng.uniform(0.005, 0.02, n))
    start = np.arange(n, dtype=np.int64) * 2 * DAY
    known = start + 5 * DAY
    known[-3:] = mf.NEVER  # still open at the end
    return {
        "raw": raw,
        "ret": ret,
        "w": np.ones(n),
        "start": start,
        "known": known,
        "firsts": start[500::250],
    }


def _walk(rows: dict[str, Any]) -> mf.FilterWalk:
    return mf.walk_filter(
        rows["raw"], rows["ret"], rows["w"], rows["start"], rows["known"], rows["firsts"]
    )


def test_each_refit_reads_only_labels_known_before_its_window() -> None:
    rows = _rows(2000, 1, 6.0)
    fw = _walk(rows)
    for r, first in zip(fw.refits, rows["firsts"], strict=True):
        assert r.n == int(np.count_nonzero(rows["known"] < first))
    assert fw.current.n == len(rows["ret"]) - 3
    assert fw.rows.tolist() == list(range(len(rows["ret"]) - 3))
    # Every label not known by window k changed: refits 0..k, and window k's P, do not move.
    k = 3
    later = rows["known"] >= rows["firsts"][k]
    moved: dict[str, Any] = {
        **rows,
        "ret": np.where(later, -rows["ret"], rows["ret"]),
        "raw": rows["raw"].copy(),
    }
    moved["raw"][later, 0] = 1 - moved["raw"][later, 0]
    other = _walk(moved)
    for a, b in zip(fw.refits[: k + 1], other.refits[: k + 1], strict=True):
        assert (a.choice, a.n, a.wins) == (b.choice, b.n, b.wins)
        assert a.model is not None
        assert b.model is not None
        np.testing.assert_array_equal(a.model.fit.lambdas, b.model.fit.lambdas)
    here = (fw.window <= k) & ~later
    np.testing.assert_array_equal(fw.p[here], other.p[here])
    # The control: a label known before the window does move it.
    flipped: dict[str, Any] = {**rows, "ret": np.where(~later, -rows["ret"], rows["ret"])}
    assert _walk(flipped).refits[k].wins != fw.refits[k].wins


def test_the_window_s_own_trades_move_neither_its_choice_nor_its_lambdas() -> None:
    rows = _rows(2000, 2, 6.0)
    fw = _walk(rows)
    for k in range(len(rows["firsts"])):
        test = fw.window == k
        rng = np.random.default_rng(k)
        moved: dict[str, Any] = {**rows, "raw": rows["raw"].copy(), "ret": rows["ret"].copy()}
        moved["raw"][test, :2] = rng.uniform(size=(int(test.sum()), 2))
        moved["ret"][test] = -moved["ret"][test]
        a, b = fw.refits[k], _walk(moved).refits[k]
        assert (a.choice, a.epv) == (b.choice, b.epv)
        assert a.model is not None
        assert b.model is not None
        np.testing.assert_array_equal(a.model.fit.lambdas, b.model.fit.lambdas)


def _null(rows: dict[str, Any]) -> tuple[float, float, float]:
    fw = _walk(rows)
    found = mf.null_test(rows["ret"], fw.window, fw.taken, np.isfinite(fw.p))
    assert found is not None
    return found


def test_a_planted_edge_beats_the_null_and_noise_does_not() -> None:
    mean, random, p = _null(_rows(3000, 3, 6.0))
    assert mean > random
    assert p < mf.ALPHA
    _, _, p = _null(_rows(3000, 4, 0.0))
    assert p >= mf.ALPHA


def test_a_filter_that_takes_every_trade_is_no_edge() -> None:
    rows = _rows(600, 5, 0.0)
    window = np.repeat([0, 1, 2], 200)
    taken = np.ones(600, dtype=np.bool_)
    found = mf.null_test(rows["ret"], window, taken, taken)
    assert found is not None
    assert found[0] == pytest.approx(found[1], rel=1e-12)
    assert found[2] == 1.0
    assert mf.null_test(rows["ret"], window, ~taken, taken) is None


# --- The features see no later bar ----------------------------------------------------------------


class _Features:
    """The features of every bar as an indicator's outputs, for the golden harness."""

    id = "meta_features"

    def __init__(self, *, future: bool = False) -> None:
        self.future = future
        days = np.arange(0, 20_000, 30, dtype=np.int64)  # a sample a month
        self.spread = (days, np.linspace(2.0, 8.0, len(days)))

    def run(self, frame: BarFrame, params: object) -> dict[str, np.ndarray]:
        source = IndicatorSource(frame, Interval.D1, lambda _: frame, ())
        out = mf.features(source, "position", self.spread, np.arange(len(frame)))
        cols = {name: out[:, j] for j, (name, _) in enumerate(mf.FEATURES)}
        if self.future:  # the next close: known only a bar later
            cols["future"] = np.append(frame.close[1:], np.nan)
        return cols


FRAME = synthetic_bars(Scenario.REVERSAL, 7, 700)


@settings(max_examples=4, deadline=None)
@given(st.lists(st.integers(280, 698), min_size=1, max_size=3))
def test_no_feature_reads_a_later_bar(ks: list[int]) -> None:
    spec: Any = _Features()
    check_no_lookahead(spec, FRAME, {}, ks)


def test_a_feature_built_from_the_future_is_caught() -> None:
    spec: Any = _Features(future=True)
    with pytest.raises(AssertionError, match="changed when later bars were added"):
        check_no_lookahead(spec, FRAME, {}, [400])


def test_the_features_are_known_where_their_indicators_are() -> None:
    out = _Features().run(FRAME, {})
    for name in ("regime", "volatility", "forecast", "spread"):
        assert np.isfinite(out[name][-50:]).all(), name
    for name in ("news", "flow"):  # no headlines nor order flow on these bars: unknown
        assert np.isnan(out[name]).all(), name


def test_the_ticket_s_line_is_the_current_refit_read_again_from_the_stored_trades(
    tmp_path: Path,
) -> None:
    rows = _rows(1500, 9, 6.0)
    fw = _walk(rows)
    trades = [
        mf.FilterTrade(
            symbol="X",
            day=date(2000, 1, 1),
            side=1,
            ret=float(r),
            holdout=False,
            refit=0,
            p=None,
            taken=True,
            weight=float(w),
            features=[None if np.isnan(v) else float(v) for v in raw],
        )
        for r, w, raw in zip(rows["ret"], rows["w"], rows["raw"], strict=True)
    ]
    last = mf.FilterRefit.model_construct(choice=fw.refits[-1].choice)
    stored = mf.MetaFilter.model_construct(trades=trades, refits=[last])
    again = mf.current_of(stored, fw.rows.tolist())
    assert fw.current.model is not None
    assert again.model is not None
    assert (again.choice, again.epv) == (fw.current.choice, fw.current.epv)
    np.testing.assert_array_equal(again.model.fit.beta, fw.current.model.fit.beta)
    # The line: that refit on the features at the decision's bar.
    store = DocumentStore(tmp_path / "app.db", "meta_filters", ChartLabError)
    store.put("M", 0, {"schema_version": SCHEMA_VERSION, "filter": {}, "rows": []})

    def nothing(_: object) -> tuple[np.ndarray, np.ndarray]:
        return np.array([], np.int64), np.array([])

    profiles: Any = SimpleNamespace(daily=nothing)
    filters = mf.Filters(store, store, store, cast(Any, None), profiles, store, thread=False)
    filters._current["M"] = filters.stamp("M"), "M", again  # pyright: ignore[reportPrivateUsage]
    source = IndicatorSource(FRAME, Interval.D1, lambda _: FRAME, ())
    line = filters.line("M", source, cast(Any, None), "position", 600)
    raw = mf.features(source, "position", profiles.daily(None), np.array([600]))
    p = again.model.predict(raw)
    assert (line.status, line.model, line.epv) == ("ready", again.choice, again.epv)
    assert (line.p, line.take) == (float(p[0]), bool(again.take(p)[0]))


def test_a_feature_mostly_one_value_still_draws_its_curve() -> None:
    rng = np.random.default_rng(11)
    n = 1500
    raw = np.full((n, len(mf.FEATURES)), np.nan)
    raw[:, 0] = np.where(rng.random(n) < 0.99, 0.0, rng.integers(1, 4, n))  # headlines: mostly 0
    raw[:, 1] = rng.uniform(size=n)
    ret = np.where(rng.random(n) < raw[:, 1], 0.02, -0.01)
    y = (ret > 0).astype(np.float64)
    r = mf.mm.refit(raw, y, np.ones(n), ret, None)
    assert r.model is not None
    assert r.kept == (0, 1)
    assert np.quantile(raw[:, 0], 0.98) == 0  # its grid of quantiles alone is one point
    for c in mf.curves(r):
        assert len(c.x) >= 2, c.feature


def test_each_row_is_its_entry_s_features_and_its_label_known_h_bars_after_its_exit() -> None:
    """``rows_of`` on a stub walk: a trade's row reads the features at the bar before its entry
    (the decision's), and its label is known at the close H bars after its exit (H the profile's
    reversal window; past the end: never); a trade entered on the first bar has no row."""
    profile = ProfileId.POSITION
    h = PROFILES[profile].reversal_window
    info = SimpleNamespace(symbol="X")
    source = IndicatorSource(FRAME, Interval.D1, lambda _: FRAME, ())
    days = np.arange(0, 20_000, 30, dtype=np.int64)
    spread = (days, np.linspace(2.0, 8.0, len(days)))
    walked = [_trade(300, 310), _trade(0, 5), _trade(690, 695)]
    held = [_trade(400, 420)]
    walk = SimpleNamespace(
        profile=profile,
        interval=Interval.D1,
        listings=[SimpleNamespace(info=info, frame=FRAME, source=source)],
        walked=SimpleNamespace(runs=[SimpleNamespace(info=info, trades=walked)]),
        held=[SimpleNamespace(info=info, trades=held)],
    )
    rows = mf.rows_of(cast(ModelWalk, walk), lambda _: spread)
    expected = [walked[0], held[0], walked[2]]  # by entry; the first bar's is dropped
    assert rows.trade == expected
    assert rows.holdout.tolist() == [False, True, False]
    time = FRAME.time
    assert rows.known.tolist() == [int(time[310 + h]), int(time[420 + h]), int(mf.NEVER)]
    assert rows.start.tolist() == [int(time[t.entry_index]) for t in expected]
    at = np.array([t.entry_index - 1 for t in expected])
    np.testing.assert_array_equal(rows.raw, mf.features(source, profile.value, spread, at))
