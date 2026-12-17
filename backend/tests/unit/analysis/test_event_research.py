"""NT5 (ADR 0168): the first research's arithmetic by hand: the forward returns and their costs, the
excursions, the episodes, the baseline, the clustering by date, the bootstrap's edge cases, the FDR
family's count, the windows, no lookahead, and a timing budget on a research-universe-sized
panel."""

from __future__ import annotations

import time
import tracemalloc

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import event_research as er
from app.analysis import setup_history as sh
from app.backtest.evaluation import fdr
from app.models.bars import BarFrame
from tests.conftest import Budget

DAY = 86_400


def frame(
    open_: list[float],
    close: list[float] | None = None,
    high: list[float] | None = None,
    low: list[float] | None = None,
    start: int = 0,
) -> BarFrame:
    o = np.asarray(open_, dtype=np.float64)
    c = o.copy() if close is None else np.asarray(close, dtype=np.float64)
    h = np.maximum(o, c) if high is None else np.asarray(high, dtype=np.float64)
    lo = np.minimum(o, c) if low is None else np.asarray(low, dtype=np.float64)
    t = start + DAY * np.arange(len(o), dtype=np.int64)
    return BarFrame(t, o, h, lo, c, c.copy(), np.ones(len(o)))


def ones(n: int) -> np.ndarray:
    return np.ones(n, dtype=np.bool_)


def at(n: int, bars: list[int]) -> np.ndarray:
    out = np.zeros(n, dtype=np.bool_)
    out[bars] = True
    return out


F = frame(
    [10, 11, 12, 13, 14, 15, 16, 17, 18, 19],
    [10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5, 17.5, 18.5, 19.5],
)


def test_forward_enters_at_the_next_open_and_leaves_h_bars_on() -> None:
    f = er.forward(F, ones(10), 2, "long", sh.Costs())
    # t = 0: entry O_1 = 11, exit C_2 = 12.5; t = 7 is the last complete (C_9).
    assert f.net[0] == pytest.approx(12.5 / 11 - 1)
    assert f.net[7] == pytest.approx(19.5 / 18 - 1)
    assert f.valid.tolist() == [True] * 8 + [False] * 2
    assert np.isnan(f.net[8:]).all()
    np.testing.assert_allclose(f.gross[:8], f.net[:8])  # no costs


def test_a_short_pays_the_commission_and_the_slippage_on_both_fills() -> None:
    c = sh.Costs(commission=0.001, slippage=0.002)
    f = er.forward(F, ones(10), 1, "short", c)
    e, x = 11 * (1 - 0.002), 11.5 * (1 + 0.002)  # a short sells lower and buys back higher
    assert f.net[0] == pytest.approx((-(x - e) - 0.001 * (e + x)) / 11)
    assert f.gross[0] == pytest.approx(-(11.5 - 11) / 11)


def test_the_walk_gives_the_same_net_and_the_excursions_by_hand() -> None:
    g = frame(
        [10, 10, 11, 12],
        close=[10, 11, 10.5, 12],
        high=[10, 12, 11, 12],
        low=[10, 9, 8, 12],
    )
    c = sh.Costs(commission=0.001, half_open=np.full(4, 0.0005), half_close=np.full(4, 0.0007))
    net, mfe, mae = er.excursions(g, np.array([0]), 2, "long", c)
    f = er.forward(g, ones(4), 2, "long", c)
    assert net[0] == pytest.approx(f.net[0])  # one implementation of the costs
    assert mfe[0] == pytest.approx(0.2)  # the high 12 over the entry 10
    assert mae[0] == pytest.approx(-0.2)  # the low 8


def test_episodes_baseline_and_counts_by_hand() -> None:
    cfg = er.Config(horizons=(2,), minimum=1, draws=50)
    s = er.SymbolInput("A", F, (at(10, [1, 2, 3, 6, 8]),), ones(10))
    r = er.study([s], cfg)
    (h,) = r.variants[0].horizons
    # Candidates with a complete window (t <= 7): 1, 2, 3, 6; episodes at h = 2: 1, 3 and 6
    # (windows [t + 1, t + 2] that never overlap: the follow-up's next trade on its exit bar).
    want = [13.5 / 12 - 1, 15.5 / 14 - 1, 18.5 / 17 - 1]  # O_2 to C_3, O_4 to C_5, O_7 to C_8
    assert h.n == 3
    assert h.mean_net == pytest.approx(np.mean(want))
    f = er.forward(F, ones(10), 2, "long", sh.Costs())
    assert h.baseline_n == 8
    assert h.baseline_mean == pytest.approx(f.net[:8].mean())
    assert h.edge == pytest.approx(np.mean(want) - f.net[:8].mean())
    assert h.hit_rate == 1.0
    assert r.occurrences_total == 5  # every occurrence with a next bar, 8's window open
    by_time = {o.time: o for o in r.occurrences}
    assert by_time[8 * DAY].nets == [None]
    assert [by_time[t * DAY].counted for t in (1, 2, 3, 6)] == [[True], [False], [True], [True]]
    assert h.nw_n == 4  # the check reads every occurrence (four dates)


def test_too_few_shows_the_count_only() -> None:
    cfg = er.Config(horizons=(1,), minimum=5)
    r = er.study([er.SymbolInput("A", F, (at(10, [1, 4]),), ones(10))], cfg)
    (h,) = r.variants[0].horizons
    assert (h.n, h.too_few, h.mean_net, h.p, h.hit_rate) == (2, True, None, None, None)


def test_clustering_by_date_averages_one_date_across_symbols() -> None:
    keys, means = er.clustered(np.array([7, 5, 5]), np.array([10.0, 1.0, 3.0]))
    assert keys.tolist() == [5, 7]
    assert means.tolist() == [2.0, 10.0]


def test_two_symbols_on_the_same_dates_are_one_cluster_each_date() -> None:
    cfg = er.Config(horizons=(1,), minimum=1, draws=50)
    sig = at(10, [1, 4, 7])
    a = er.SymbolInput("A", F, (sig,), ones(10))
    b = er.SymbolInput("B", F, (sig,), ones(10))
    (h,) = er.study([a, b], cfg).variants[0].horizons
    assert (h.n, h.dates) == (6, 3)


def test_the_bootstrap_p_of_no_excess_is_one_and_of_a_constant_excess_its_floor() -> None:
    cfg = er.Config(horizons=(1,), draws=99, block=2)
    keys = np.arange(10)
    assert er.bootstrap_test(keys, np.ones(10), np.zeros(10), cfg).p == 1.0
    test = er.bootstrap_test(keys, np.ones(10), np.full(10, 0.01), cfg)
    assert test.p == pytest.approx(1 / 100)  # never |x* - x| >= |x|: (1 + 0) / (B + 1)
    assert test.edge_ci is not None
    assert test.edge_ci.low == pytest.approx(0.01)
    assert er.bootstrap_test(np.array([3]), np.ones(1), np.ones(1), cfg).p is None


def test_the_fdr_family_counts_the_set_each_symbol_every_horizon_and_value() -> None:
    rng = np.random.default_rng(3)
    n = 300
    prices = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    g = frame(list(prices), list(prices * np.exp(rng.normal(0, 0.005, n))))
    cfg = er.Config(horizons=(1, 3), minimum=5, draws=200)
    sig = (rng.random(n) < 0.2, rng.random(n) < 0.3)
    syms = [er.SymbolInput(name, g, sig, ones(n)) for name in ("A", "B")]
    r = er.study(syms, cfg)
    assert r.family == 2 * 2 * 3  # 2 values x 2 horizons x (the set + 2 symbols)
    ps = [h.p for v in r.variants for h in v.horizons]
    ps += [sh_.p for v in r.variants for s in v.symbols for sh_ in s.horizons]
    assert all(p is not None for p in ps)
    qs = [h.q for v in r.variants for h in v.horizons]
    qs += [sh_.q for v in r.variants for s in v.symbols for sh_ in s.horizons]
    order = [h.p for v in r.variants for h in v.horizons]
    assert len(qs) == len(order) + 8
    whole = fdr(np.asarray([p for p in ps if p is not None]), "bh")
    assert sorted(q for q in qs if q is not None) == pytest.approx(sorted(whole.tolist()))


def test_random_times_are_matched_and_reproducible() -> None:
    cfg = er.Config(horizons=(1,), minimum=1, draws=300, seed=5)
    s = er.SymbolInput("A", F, (at(10, [2, 5]),), ones(10))
    one = er.study([s], cfg).variants[0].horizons[0]
    two = er.study([s], cfg).variants[0].horizons[0]
    assert one.random_mean == two.random_mean
    assert one.random_percentile is not None
    assert 0 <= one.random_percentile <= 100
    f = er.forward(F, ones(10), 1, "long", sh.Costs())
    assert one.random_mean == pytest.approx(f.net[:9].mean(), abs=0.01)  # one year: any bar


def test_by_year_and_by_regime() -> None:
    long_ = frame(list(np.linspace(10, 20, 800)), list(np.linspace(10.1, 20.1, 800)))
    regime = np.where(np.arange(800) < 400, 1.0, -1.0)
    regime[:10] = np.nan
    sig = at(800, [5, 100, 500, 700])
    cfg = er.Config(horizons=(1,), minimum=1, draws=20)
    (h,) = (
        er.study([er.SymbolInput("A", long_, (sig,), ones(800), regime=regime)], cfg)
        .variants[0]
        .horizons
    )
    assert [(g.label, g.n) for g in h.years] == [("1970", 2), ("1971", 2)]
    assert [(g.label, g.n) for g in h.regimes] == [("warm-up", 1), ("trend", 1), ("reversion", 2)]


def test_the_path_starts_at_the_entry_bars_close() -> None:
    cfg = er.Config(horizons=(1, 3), minimum=1, draws=10)
    v = er.study([er.SymbolInput("A", F, (at(10, [0]),), ones(10))], cfg).variants[0]
    assert [p.bar for p in v.path] == [1, 2, 3]
    assert v.path[0].mean == pytest.approx(11.5 / 11 - 1)
    assert v.path[2].mean == pytest.approx(13.5 / 11 - 1)


def test_the_window_around_an_event() -> None:
    assert er.around_mask(np.array([10, 20, 30, 40, 50]), np.array([25]), -1, 1).tolist() == [
        False,
        True,
        True,
        True,
        False,
    ]


@settings(max_examples=40, deadline=None)
@given(
    st.lists(st.floats(1, 100), min_size=12, max_size=40),
    st.integers(1, 5),
    st.integers(0, 10),
    st.floats(0.5, 2),
)
def test_no_lookahead_the_forward_return_reads_only_bars_after_t(
    prices: list[float], h: int, t: int, factor: float
) -> None:
    """Changing bar t and every bar before it leaves t's forward return as it was: it starts
    after the occurrence (``check_no_lookahead``'s mirror for an outcome)."""
    g = frame(prices, [p * 1.01 for p in prices])
    t = min(t, len(prices) - 1)
    o, c = g.open.copy(), g.close.copy()
    o[: t + 1] *= factor
    c[: t + 1] *= factor
    moved = BarFrame(g.time, o, np.maximum(o, c), np.minimum(o, c), c, c, g.volume)
    a = er.forward(g, ones(len(g)), h, "long", sh.Costs())
    b = er.forward(moved, ones(len(g)), h, "long", sh.Costs())
    np.testing.assert_equal(a.net[t], b.net[t])


@settings(max_examples=40, deadline=None)
@given(st.lists(st.integers(0, 400), max_size=8), st.integers(0, 3), st.integers(0, 3))
def test_no_lookahead_a_window_after_an_event_reads_only_events_known_by_the_close(
    known: list[int], start: int, span: int
) -> None:
    closes = np.arange(10, 400, 10)
    events = np.asarray(sorted(known), dtype=np.int64)
    full = er.around_mask(closes, events, start, start + span)
    for k in range(len(closes)):
        seen = events[events < closes[k]]
        prefix = er.around_mask(closes[: k + 1], seen, start, start + span)
        assert prefix[k] == full[k]


def test_timing_on_a_research_universe_sized_panel(budget: Budget) -> None:
    """600 symbols of 2,600 daily bars (the S&P 500 since 2016 and its past members), four
    horizons, 1,000 draws: within 120 s (about 15 s here; CI's Windows runners are slower)."""
    rng = np.random.default_rng(0)
    n = 2600
    syms: list[er.SymbolInput] = []
    for k in range(600):
        p = 50 * np.exp(np.cumsum(rng.normal(0, 0.015, n)))
        g = frame(list(p), list(p * np.exp(rng.normal(0, 0.005, n))))
        regime = rng.choice([-1.0, 0.0, 1.0], n)
        syms.append(er.SymbolInput(f"S{k}", g, (rng.random(n) < 0.03,), ones(n), regime=regime))
    started = time.perf_counter()
    r = er.study(syms, er.Config(horizons=(1, 5, 10, 21)))
    took = time.perf_counter() - started
    assert r.variants[0].horizons[0].n > 10_000
    budget(took, 120)


def test_the_edge_is_over_each_symbols_own_baseline_and_its_interval_holds_it() -> None:
    """A rises 1% a bar and B 0.1%: an occurrence earns exactly its symbol's baseline, so the
    edge is 0 (not the mean net less the baseline pooled over both, which A's count would pull)."""
    n = 500
    up = [float(x) for x in np.geomspace(10, 20, n)]
    a = frame(up, [x * 1.01 for x in up])
    b = frame(up, [x * 1.001 for x in up], start=10_000 * DAY)
    cfg = er.Config(horizons=(1,), minimum=1, draws=200)
    syms = [
        er.SymbolInput("A", a, (at(n, list(range(0, 400, 2))),), ones(n)),
        er.SymbolInput("B", b, (at(n, list(range(0, 400, 20))),), ones(n)),
    ]
    (h,) = er.study(syms, cfg).variants[0].horizons
    assert h.edge is not None
    assert h.edge == pytest.approx(0, abs=1e-12)
    assert h.edge_ci is not None
    assert h.edge_ci.low <= h.edge <= h.edge_ci.high
    assert h.mean_ci is not None
    assert h.mean_net is not None
    assert h.mean_ci.low <= h.mean_net <= h.mean_ci.high


def test_intraday_occurrences_of_one_day_are_one_cluster() -> None:
    hourly = frame(list(np.linspace(10, 12, 60)), list(np.linspace(10.1, 12.1, 60)))
    hourly = BarFrame(
        3600 * np.arange(60, dtype=np.int64),
        hourly.open,
        hourly.high,
        hourly.low,
        hourly.close,
        hourly.adj_close,
        hourly.volume,
    )
    cfg = er.Config(horizons=(1,), minimum=1, draws=20)
    (h,) = (
        er.study([er.SymbolInput("A", hourly, (at(60, [1, 3, 30]),), ones(60))], cfg)
        .variants[0]
        .horizons
    )
    assert (h.n, h.dates) == (3, 2)  # hours 1 and 3 on day 0, hour 30 on day 1


def test_a_long_horizon_on_many_bars_does_not_hold_a_bars_by_horizon_matrix() -> None:
    n = 20_000
    g = frame(list(np.geomspace(10, 30, n)), list(np.geomspace(10.05, 30.05, n)))
    cfg = er.Config(horizons=(1, 252), minimum=1, draws=10)
    s = er.SymbolInput("A", g, (at(n, list(range(0, n - 300, 997))),), ones(n))
    tracemalloc.start()
    er.study([s], cfg)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert peak < 25e6  # n x 252 floats alone are 40 MB


def test_by_year_is_in_year_order_across_symbols() -> None:
    n = 800
    g = frame(list(np.linspace(10, 20, n)), list(np.linspace(10.1, 20.1, n)))
    cfg = er.Config(horizons=(1,), minimum=1, draws=20)
    syms = [
        er.SymbolInput("A", g, (at(n, [500]),), ones(n)),  # 1971
        er.SymbolInput("B", g, (at(n, [5]),), ones(n)),  # 1970
    ]
    (h,) = er.study(syms, cfg).variants[0].horizons
    assert [y.label for y in h.years] == ["1970", "1971"]
