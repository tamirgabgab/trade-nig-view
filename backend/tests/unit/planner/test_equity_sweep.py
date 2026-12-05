"""ES3c's sweep: every case against a loop of the one-case ``equity_compare`` (the scoreboard),
the axes, the sale bar on the 24 months' date, the skipped cases, the statistics against numpy
and the histogram's counts summing to the cases, and hypothesis properties."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.indicators.espp_price import add_months
from app.models.bars import BarFrame, FloatArray, IntArray
from app.planner.equity_compare import Terms, equity_compare
from app.planner.equity_sweep import (
    MAX_CASES,
    RSU_METRICS,
    Axis,
    Base,
    Metric,
    SweepError,
    Unit,
    axis_values,
    sweep,
)
from tests.golden.harness import golden_frames

DAY = 86_400
METRICS: tuple[Metric, ...] = (
    "espp_vs_regular", "rsu_vs_regular", "net_regular", "net_espp", "net_rsu", "annual_regular",
    "annual_espp", "money_regular", "money_espp", "money_rsu", "winner",
)  # fmt: skip


def ts(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


FRAMES = golden_frames()
FRAME = FRAMES[sorted(FRAMES)[0]]


def series(frame: BarFrame, terms: Terms) -> tuple[IntArray, FloatArray, FloatArray, FloatArray]:
    out = CATALOG["espp_price"].run(
        frame, {"lookback_months": terms.lookback_months, "rsu_line": True}
    )
    return frame.time, out["source"], out["price"], out["rsu"]


def one_case(
    time: IntArray,
    s: FloatArray,
    p: FloatArray,
    a: FloatArray,
    i: int,
    sale_date: int,
    terms: Terms,
    metric: Metric,
) -> float:
    """The scoreboard's model: ``equity_compare`` from bar i, read at the sale bar."""
    j = int(np.searchsorted(time, sale_date, side="left"))
    if j >= len(time) or j <= i or not np.isfinite(p[i]):
        return np.nan
    grant = float(a[i]) if np.isfinite(a[i]) else None
    r = equity_compare(time, s, i, float(p[i]), grant, terms)
    k = j - i
    vested = r.vest_time is None or int(time[j]) >= r.vest_time
    rsu = np.nan if r.rsu is None or not vested else float(r.rsu.net_pct[k])
    reg, espp = float(r.regular.net_pct[k]), float(r.espp.net_pct[k])
    x = terms.amount
    values: dict[Metric, float] = {
        "espp_vs_regular": espp - reg,
        "rsu_vs_regular": (x or 10_000.0) * (rsu - reg),
        "net_regular": reg,
        "net_espp": espp,
        "net_rsu": rsu,
        "annual_regular": float(r.regular.annual_net[k]),
        "annual_espp": float(r.espp.annual_net[k]),
        "money_regular": float(r.regular.net[k]),
        "money_espp": float(r.espp.net[k]),
        "money_rsu": np.nan if np.isnan(rsu) or r.rsu is None else float(r.rsu.net[k]),
        "winner": float(espp > reg),
    }
    return values[metric]


@pytest.mark.parametrize("metric", METRICS)
@pytest.mark.parametrize(
    "terms",
    [
        Terms(),
        Terms(start="offering", lookback_months=12, amount=5_000.0, vesting_months=12),
    ],
)
def test_every_case_matches_equity_compare(metric: Metric, terms: Terms) -> None:
    time, s, p, a = series(FRAME, terms)
    x = Axis("t0", int(time[len(time) // 4]), int(time[-1]), 7)
    y = Axis("holding", 3, 30, 9)
    r = sweep(time, s, p, a, x, y, Base(), terms, metric)
    xs, idx = axis_values(time, x)
    assert idx is not None
    assert len(r.value) == len(xs) * 4
    for k in range(len(r.value)):
        i, h = int(idx[k // 4]), int(r.y[k % 4])
        sale = int(add_months(time[i : i + 1], h)[0])
        want = one_case(time, s, p, a, i, sale, terms, metric)
        got = float(r.value[k])
        assert np.isnan(got) == np.isnan(want), (k, got, want)
        if not np.isnan(want):
            np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-12)


def test_the_rates_and_the_vesting_against_the_loop() -> None:
    terms = Terms(vesting_months=6)
    time, s, p, a = series(FRAME, terms)
    t0 = int(time[len(time) // 3])
    x = Axis("marginal", 0.31, 0.50, 0.01)
    y = Axis("vesting", 0, 48, 3)
    r = sweep(time, s, p, a, x, y, Base(t0=t0, holding_months=18), terms, "net_rsu")
    i = int(np.searchsorted(time, t0))
    sale = int(add_months(time[i : i + 1], 18)[0])
    for k in range(len(r.value)):
        m, v = float(r.x[k // len(r.y)]), int(r.y[k % len(r.y)])
        case = Terms(marginal_rate=m, vesting_months=v)
        want = one_case(time, s, p, a, i, sale, case, "net_rsu")
        got = float(r.value[k])
        assert np.isnan(got) == np.isnan(want)
        if not np.isnan(want):
            np.testing.assert_allclose(got, want, rtol=1e-9)
    # A lot that vests after the 18 months' sale is skipped.
    assert np.isnan(r.value[-1])
    assert np.isfinite(r.value[0])


# A hand case: daily bars over 2024-2026, the 24 months' date a Saturday.
HAND_DAYS = [ts("2024-01-06") + d * DAY for d in range(0, 3 * 366)]
HAND_TIME = np.array([t for t in HAND_DAYS if datetime.fromtimestamp(t, UTC).weekday() < 5])
HAND_S = np.full(len(HAND_TIME), 120.0)
HAND_S[0] = 100.0
HAND_P = np.full(len(HAND_TIME), 85.0)
HAND_A = np.full(len(HAND_TIME), 90.0)


def test_the_sale_bar_is_the_first_at_or_after_the_date_on_the_24_months() -> None:
    # Bought Monday 8 Jan 2024 (bar 0 is 2024-01-08); 24 months on is Thursday 8 Jan 2026.
    # Bought on the first bar; sale dates 23 and 24 months on; the second on its date: capital.
    r = sweep(
        HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("holding", 23, 24, 1), None,
        Base(t0=int(HAND_TIME[0])), Terms(), "net_espp",
    )  # fmt: skip
    w, gain = 15.0, 35.0
    before = (1 - 0.47) * gain / 85.0
    after = (gain - 0.47 * w - 0.25 * (gain - w)) / 85.0
    np.testing.assert_allclose(r.value, [before, after], rtol=1e-12)
    # A sale date on a Saturday moves to Monday's bar, never back to Friday's.
    saturday = ts("2025-03-08")
    r = sweep(
        HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("marginal", 0.47, 0.47, 0.01), None,
        Base(t0=int(HAND_TIME[0]), sale=saturday), Terms(), "net_espp",
    )  # fmt: skip
    assert int(r.sale[0]) == ts("2025-03-10")


def test_skipped_cases_are_counted_not_dropped() -> None:
    # Sales past the last bar: the later purchases of a 24 months' holding.
    r = sweep(
        HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("t0", int(HAND_TIME[0]), int(HAND_TIME[-1]), 20),
        None, Base(), Terms(), "espp_vs_regular",
    )  # fmt: skip
    assert r.stats.count + r.stats.skipped == len(r.value)
    assert r.stats.skipped > 0
    assert np.isnan(r.value[-1])
    assert sum(r.counts) == r.stats.count


def test_statistics_against_numpy() -> None:
    time, s, p, a = series(FRAME, Terms())
    r = sweep(
        time, s, p, a, Axis("t0", int(time[0]), int(time[-1]), 3), None, Base(), Terms(),
        "espp_vs_regular",
    )  # fmt: skip
    v = r.value[np.isfinite(r.value)]
    st_ = r.stats
    assert st_.count == len(v)
    got = [st_.median, st_.mean, st_.p10, st_.p90, st_.above_zero]
    np.testing.assert_allclose(
        [g if g is not None else np.nan for g in got],
        [np.median(v), v.mean(), np.percentile(v, 10), np.percentile(v, 90), np.mean(v > 0)],
    )
    assert st_.worst is not None
    assert st_.best is not None
    assert r.value[st_.worst] == v.min()
    assert r.value[st_.best] == v.max()
    assert sum(r.counts) == len(v)
    assert len(r.edges) == len(r.counts) + 1
    # The overlap: the computed purchases' span over the 24 months, plus one.
    bought = r.t0[np.isfinite(r.value)]
    span = (bought.max() - bought.min()) / DAY
    assert st_.independent == int(span // (24 * 365.25 / 12)) + 1


def test_winner_counts_the_regular_and_the_espp_buyer() -> None:
    time, s, p, a = series(FRAME, Terms())
    r = sweep(
        time, s, p, a, Axis("t0", int(time[0]), int(time[-1]), 5), None, Base(), Terms(), "winner"
    )
    v = r.value[np.isfinite(r.value)]
    assert np.all((v == 0) | (v == 1))
    assert r.counts.tolist() == [int(np.count_nonzero(v == 0)), int(np.count_nonzero(v == 1))]


def test_a_constant_metric_gives_one_bin() -> None:
    r = sweep(
        HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("marginal", 0.31, 0.5, 0.01), None,
        Base(t0=int(HAND_TIME[0]), holding_months=6), Terms(), "net_regular",
    )  # fmt: skip
    assert r.counts.tolist() == [len(r.value)]
    assert r.edges[0] == r.edges[1]


@pytest.mark.parametrize(
    ("unit", "step", "count"),
    # 40 days from Monday 8 Jan 2024: 30 bars (every 5th: 6), 9 dates 5 days apart, 2 months.
    [("trading", 5, 6), ("calendar", 5, 9), ("months", 1, 2)],
)
def test_date_axes_by_unit(unit: Unit, step: int, count: int) -> None:
    start = int(HAND_TIME[0])
    xs, idx = axis_values(HAND_TIME, Axis("t0", start, start + 40 * DAY, step, unit))
    assert idx is not None
    assert len(xs) == len(idx) == count
    assert np.all(np.diff(idx) > 0)


def test_refusals() -> None:
    t, s, p, a = HAND_TIME, HAND_S, HAND_P, HAND_A
    with pytest.raises(SweepError, match="different"):
        sweep(t, s, p, a, Axis("marginal", 0.3, 0.4, 0.01), Axis("marginal", 0.3, 0.4, 0.01),
              Base(t0=int(t[0])), Terms(), "net_espp")  # fmt: skip
    with pytest.raises(SweepError, match="not both"):
        sweep(t, s, p, a, Axis("holding", 1, 4, 1), Axis("sale", int(t[0]), int(t[-1]), 50),
              Base(t0=int(t[0])), Terms(), "net_espp")  # fmt: skip
    with pytest.raises(SweepError, match="Pick the purchase day"):
        sweep(t, s, p, a, Axis("holding", 1, 4, 1), None, Base(), Terms(), "net_espp")
    with pytest.raises(SweepError, match="at most"):
        sweep(t, s, p, a, Axis("t0", int(t[0]), int(t[-1]), 1), Axis("holding", 1, 48, 1),
              Base(), Terms(), "net_espp")  # fmt: skip
    assert len(HAND_TIME) * 48 > MAX_CASES
    # Refused before the axis is built: a century of calendar days, a step of a cent of a percent.
    with pytest.raises(SweepError, match="at most"):
        axis_values(t, Axis("t0", 0, 100 * 365 * DAY, 1, "calendar"))
    with pytest.raises(SweepError, match="at most"):
        axis_values(t, Axis("t0", 0, 4_000 * 365 * DAY, 1, "months"))
    with pytest.raises(SweepError, match="at most"):
        axis_values(t, Axis("marginal", 0, 0.99, 0.000001))


def test_months_are_whole_and_within_the_panel_bounds() -> None:
    held, _ = axis_values(HAND_TIME, Axis("holding", -3, 200, 25.5))
    assert held.tolist() == [1, 22, 48, 74, 99, 120]
    vest, _ = axis_values(HAND_TIME, Axis("vesting", 0, 60, 0.4))
    assert vest[0] == 0
    assert vest[-1] == 48
    assert np.all(vest == np.round(vest))
    assert np.all(np.diff(vest) > 0)


def test_the_vesting_moves_only_the_rsu_metrics() -> None:
    assert {"net_rsu", "money_rsu", "rsu_vs_regular"} == set(RSU_METRICS)
    base = Base(t0=int(HAND_TIME[0]), holding_months=12)
    r = sweep(HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("vesting", 0, 24, 6), None, base, Terms(),
              "net_espp")  # fmt: skip
    assert np.all(r.value == r.value[0])


@settings(max_examples=60, deadline=None)
@given(m=st.floats(0.0, 0.6), lo=st.floats(0.0, 0.3))
def test_a_higher_marginal_rate_never_raises_the_rsu_net(m: float, lo: float) -> None:
    base = Base(t0=int(HAND_TIME[0]), holding_months=12)
    r = sweep(HAND_TIME, HAND_S, HAND_P, HAND_A, Axis("marginal", lo, lo + m, 0.05), None, base,
              Terms(), "net_rsu")  # fmt: skip
    assert np.all(np.diff(r.value) <= 1e-12)
