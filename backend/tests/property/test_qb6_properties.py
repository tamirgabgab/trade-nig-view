"""Property tests for QB6's indicators (ADR 0152): bounds, invariants and no lookahead."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.harness import check_no_lookahead
from tests.property.test_bands_oscillators_properties import bars

PARAMS: dict[str, dict[str, object]] = {
    "adx": {"di_length": 3, "adx_length": 4},
    "supertrend": {"atr_length": 3, "factor": 1.5},
    "keltner": {"length": 4, "atr_length": 3, "bb_length": 5},
    "momentum_12_1": {"length": 6, "skip": 2},
    "high_52w": {"length": 5},
    "rvol": {"length": 2, "zone": "UTC"},
}


def _ks(data: st.DataObject, frame: BarFrame) -> list[int]:
    return data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], _ks(data, frame))


@settings(max_examples=30, deadline=None)
@given(data=st.data(), frame=bars())
def test_avwap_has_no_lookahead_and_stays_in_the_range_since_its_anchor(
    data: st.DataObject, frame: BarFrame
) -> None:
    """An anchor a second after a bar (never midnight) starts at the next bar."""
    start = data.draw(st.integers(0, len(frame) - 1))
    params = {"anchor": int(frame.time[start]) + 1}
    check_no_lookahead(CATALOG["avwap"], frame, params, _ks(data, frame))
    vwap = CATALOG["avwap"].run(frame, params)["vwap"]
    price = (frame.high + frame.low + frame.close) / 3
    seen = ~np.isnan(vwap)
    assert not seen[: start + 1].any()
    for t in np.flatnonzero(seen):
        since = price[: t + 1][~np.isnan(vwap[: t + 1])]
        assert since.min() - 1e-9 <= vwap[t] <= since.max() + 1e-9


def _expected_start(keys: np.ndarray, key: int) -> int | None:
    """The first bar whose key is at or after ``key``; None before the first bar or after the
    last (``avwap.anchor_bar``'s rule, written out)."""
    later = np.flatnonzero(keys >= key)
    return None if key < keys[0] or len(later) == 0 else int(later[0])


def _check_avwap_from(data: st.DataObject, frame: BarFrame, anchor: int, start: int | None) -> None:
    params = {"anchor": anchor}
    check_no_lookahead(CATALOG["avwap"], frame, params, _ks(data, frame))
    vwap = CATALOG["avwap"].run(frame, params)["vwap"]
    if start is None:
        assert np.isnan(vwap).all()
        return
    assert not (~np.isnan(vwap[:start])).any()  # nothing before the anchor's bar
    volume_since = np.cumsum(frame.volume[start:])
    np.testing.assert_array_equal(~np.isnan(vwap[start:]), volume_since > 0)


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), first_day=st.integers(10_000, 20_000))
def test_avwap_on_daily_bars_has_no_lookahead(
    data: st.DataObject, frame: BarFrame, first_day: int
) -> None:
    """QB9's review: the daily branch (no session column) of the anchor's bar, at no lookahead.
    Days with gaps (weekends, holidays); the anchor anywhere in a day, on a missing day, before
    the first bar or after the last: it starts at the first bar of its day or later."""
    gaps = data.draw(st.lists(st.integers(1, 4), min_size=len(frame), max_size=len(frame)))
    day = first_day + np.cumsum(np.asarray(gaps, dtype=np.int64)) - gaps[0]
    daily = BarFrame.from_columns(
        time=day * SECONDS_PER_DAY,
        open=frame.open,
        high=frame.high,
        low=frame.low,
        close=frame.close,
        volume=frame.volume,
    )
    assert daily.session is None
    anchor_day = data.draw(st.integers(int(day[0]) - 2, int(day[-1]) + 2))
    anchor = anchor_day * SECONDS_PER_DAY + data.draw(st.integers(0, SECONDS_PER_DAY - 1))
    _check_avwap_from(data, daily, anchor, _expected_start(day, anchor_day))


@settings(max_examples=40, deadline=None)
@given(
    data=st.data(),
    frame=bars(),
    first=st.integers(10_000 * SECONDS_PER_DAY, 20_000 * SECONDS_PER_DAY),
    offset=st.integers(0, 8 * 3_600),
)
def test_avwap_anchored_at_midnight_on_intraday_bars_has_no_lookahead(
    data: st.DataObject, frame: BarFrame, first: int, offset: int
) -> None:
    """QB9's review: the intraday branch of an anchor at 00:00 UTC (a day, placed on daily bars),
    at no lookahead. Sessions are day numbers that start ``offset`` seconds after midnight UTC,
    so bars just after midnight are the previous evening's session; the anchor starts at its
    day's session's first bar (or a later session's), never at those bars."""
    steps = data.draw(
        st.lists(st.sampled_from([900, 3_600, 6 * 3_600, 20 * 3_600]), min_size=len(frame))
    )[: len(frame)]
    time = first + np.cumsum(np.asarray(steps, dtype=np.int64)) - steps[0]
    session = (time - offset) // SECONDS_PER_DAY
    intraday = BarFrame.from_columns(
        time=time,
        open=frame.open,
        high=frame.high,
        low=frame.low,
        close=frame.close,
        volume=frame.volume,
    ).with_session(session)
    anchor_day = data.draw(st.integers(int(session[0]) - 1, int(session[-1]) + 1))
    _check_avwap_from(
        data, intraday, anchor_day * SECONDS_PER_DAY, _expected_start(session, anchor_day)
    )


@settings(max_examples=40, deadline=None)
@given(frame=bars())
def test_bounds(frame: BarFrame) -> None:
    dmi = CATALOG["adx"].run(frame, PARAMS["adx"])
    for values in dmi.values():
        finite = values[~np.isnan(values)]
        assert ((finite >= -1e-9) & (finite <= 100 + 1e-9)).all()
    kc = CATALOG["keltner"].run(frame, PARAMS["keltner"])
    ok = ~np.isnan(kc["upper"])
    assert (kc["upper"][ok] >= kc["basis"][ok] - 1e-9).all()
    assert (kc["basis"][ok] >= kc["lower"][ok] - 1e-9).all()
    assert set(np.unique(kc["squeeze"][~np.isnan(kc["squeeze"])])) <= {0.0, 1.0}
    ratio = CATALOG["high_52w"].run(frame, PARAMS["high_52w"])["ratio"]
    assert (ratio[~np.isnan(ratio)] <= 1 + 1e-12).all()


@settings(max_examples=40, deadline=None)
@given(frame=bars())
def test_supertrend_is_one_line_on_the_right_side_of_the_close(frame: BarFrame) -> None:
    out = CATALOG["supertrend"].run(frame, PARAMS["supertrend"])
    up, down = ~np.isnan(out["up"]), ~np.isnan(out["down"])
    assert not (up & down).any()
    warm = PARAMS["supertrend"]["atr_length"]
    assert isinstance(warm, int)
    assert (up | down)[warm:].all()
    assert (frame.close[up] >= out["up"][up] - 1e-9).all()
    assert (frame.close[down] <= out["down"][down] + 1e-9).all()


@settings(max_examples=30, deadline=None)
@given(frame=bars(), scale=st.sampled_from([0.5, 3.0, 1e3]))
def test_rvol_does_not_depend_on_the_volume_unit(frame: BarFrame, scale: float) -> None:
    scaled = BarFrame.from_columns(
        time=frame.time,
        open=frame.open,
        high=frame.high,
        low=frame.low,
        close=frame.close,
        volume=frame.volume * scale,
    ).with_session(frame.session)
    spec, params = CATALOG["rvol"], PARAMS["rvol"]
    want = spec.run(frame, params)["rvol"]
    np.testing.assert_allclose(spec.run(scaled, params)["rvol"], want, rtol=1e-12, equal_nan=True)


def _with_close(frame: BarFrame, close: np.ndarray) -> BarFrame:
    return BarFrame.from_columns(
        time=frame.time, open=close, high=close, low=close, close=close, volume=frame.volume
    )


BENCHMARKED = {
    "beta_vs": {"benchmark": "SPY", "length": 5},
    "corr_vs": {"benchmark": "SPY", "length": 5},
    "rel_strength": {"benchmark": "SPY", "show": "slope", "slope_length": 4},
    "rotation": {"benchmark": "SPY", "strength": 5, "momentum": 3, "normalized": True},
}


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(min_size=3))
def test_benchmark_indicators_have_no_lookahead(data: st.DataObject, frame: BarFrame) -> None:
    """A prefix of the stock's bars with the whole benchmark gives the same values: the benchmark's
    later bars never reach back (they align on equal times only, some of them missing)."""
    kept = data.draw(st.lists(st.booleans(), min_size=len(frame), max_size=len(frame)))
    bench = _with_close(frame, frame.close[::-1].copy()).take(np.array(kept, dtype=np.bool_))
    peer = {"SPY": bench}
    for name, params in BENCHMARKED.items():
        spec = CATALOG[name]
        full = spec.run(frame, params, peers=peer)
        for k in _ks(data, frame):
            prefix = spec.run(frame.take(slice(0, k + 1)), params, peers=peer)
            for out, values in full.items():
                np.testing.assert_allclose(
                    prefix[out][k], values[k], rtol=1e-12, atol=1e-12, equal_nan=True
                )


@settings(max_examples=40, deadline=None)
@given(
    steps=st.lists(st.integers(-100, 100), min_size=3, max_size=80),
    power=st.sampled_from([0.5, 2.0, 3.0]),
)
def test_beta_scales_with_the_power_and_corr_is_bounded(steps: list[int], power: float) -> None:
    """P = B^k has log returns k times B's: beta k, correlation 1 where B moves (log steps of
    whole thousandths, so a move is never a rounding error)."""
    close = 100 * np.exp(np.cumsum(np.array(steps, dtype=np.float64) / 1000))
    n = len(close)
    bench = BarFrame.from_columns(
        time=np.arange(n) * 86_400,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=np.ones(n),
    )
    stock = _with_close(bench, close**power)
    params, peer = {"benchmark": "SPY", "length": 5}, {"SPY": bench}
    beta = CATALOG["beta_vs"].run(stock, params, peers=peer)["beta"]
    corr = CATALOG["corr_vs"].run(stock, params, peers=peer)["corr"]
    np.testing.assert_allclose(beta[~np.isnan(beta)], power, rtol=1e-6)
    np.testing.assert_allclose(corr[~np.isnan(corr)], 1.0, rtol=1e-6)
    rs = CATALOG["rel_strength"].run(bench, {"benchmark": "SPY"}, peers=peer)["ratio"]
    np.testing.assert_allclose(rs, 1.0)
