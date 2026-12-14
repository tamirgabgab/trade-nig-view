"""Hand-computed vectors for ``app.analysis.setup_history`` (DT1)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import NormalDist

import numpy as np
import pytest

from app.analysis import setup_history as sh
from app.models.bars import BarFrame

SIGMA = 0.01
UNIT = 1 - math.exp(-0.01)  # the planned risk of a 1-sigma stop, per unit of entry


def frame_of(
    rows: Sequence[tuple[float, float, float, float]], session: list[int] | None = None
) -> BarFrame:
    o, h, lo, c = (np.array(col, dtype=np.float64) for col in zip(*rows, strict=True))
    t = np.arange(len(rows), dtype=np.int64) * (300 if session else 86_400)
    f = BarFrame.from_columns(t, o, h, lo, c)
    return f if session is None else f.with_session(np.array(session, dtype=np.int64))


def one(
    rows: Sequence[tuple[float, float, float, float]], h: int = 5, costs: sh.Costs | None = None
) -> sh.Played:
    frame = frame_of(rows)
    sigma = np.full(len(rows), SIGMA)
    return sh.play(frame, sigma, np.array([0]), 2.0, 1.0, h, "long", costs or sh.Costs())


def test_a_target_hit_is_its_r_with_the_excursions_held() -> None:
    p = one([(100, 100, 100, 100), (100, 101, 99.5, 100.5), (100.5, 102.5, 100, 102)])
    assert p.code.tolist() == [sh.TARGET]
    assert p.exit.tolist() == [2]
    assert p.r_gross[0] == pytest.approx(2.0302515071109313, rel=1e-12)
    assert p.mfe[0] == pytest.approx(2.0302515071109313, rel=1e-12)  # the target, not the high
    assert p.mae[0] == pytest.approx(0.005 / UNIT, rel=1e-12)  # bar 1's low, 99.5
    assert p.r_net[0] == pytest.approx(p.r_gross[0], rel=1e-12)  # no costs


def test_a_gap_through_the_stop_exits_at_the_open() -> None:
    p = one([(100, 100, 100, 100), (100, 100.2, 99.8, 100), (98, 98.5, 97, 98)])
    assert p.code.tolist() == [sh.STOP]
    assert p.r_gross[0] == pytest.approx(-2.0100166666389017, rel=1e-12)
    assert p.mae[0] == pytest.approx(2.0100166666389017, rel=1e-12)


def test_a_bar_touching_both_levels_is_the_stop_and_the_bridge_splits_it() -> None:
    p = one([(100, 100, 100, 100), (100, 103, 98, 100.5)])
    assert p.code.tolist() == [sh.BOTH]
    assert p.r_gross[0] == pytest.approx(-1.0, rel=1e-12)
    assert 0 < p.p_up[0] < 1
    assert p.r_net_target[0] == pytest.approx(2.0302515071109313, rel=1e-12)


def test_a_both_bars_held_mfe_stops_at_the_target() -> None:
    """DT16's review (DT-D9, ADR 0140): the bar is the stop, so the high past the target (103,
    3.0 R) was never held; the MFE the quantiles read stops at the target's 2.03 R."""
    p = one([(100, 100, 100, 100), (100, 103, 98, 100.5)])
    assert p.mfe[0] == pytest.approx(0.03 / UNIT, rel=1e-12)  # the high, as the golden model
    assert p.mfe_held[0] == pytest.approx(2.0302515071109313, rel=1e-12)
    target = one([(100, 100, 100, 100), (100, 101, 99.5, 100.5), (100.5, 102.5, 100, 102)])
    assert target.mfe_held[0] == target.mfe[0]  # only a both bar is held at the target
    assert sh.excursions(p)["losers"][1][0] == pytest.approx(2.0302515071109313, rel=1e-12)


def test_a_gap_through_the_stop_holds_no_mfe_on_its_bar() -> None:
    """DT17 (DT-22, ADR 0144): the trade closed at the gap's open, past the stop, so that bar's
    high (103, past the target) was never held: the MFE held is bar 1's high, 100.2."""
    gap = one([(100, 100, 100, 100), (100, 100.2, 99.8, 100), (98, 103, 97, 102)])
    assert gap.code.tolist() == [sh.STOP]
    assert gap.mfe[0] == pytest.approx(0.03 / UNIT, rel=1e-12)  # the high, as the golden model
    assert gap.mfe_held[0] == pytest.approx(0.002 / UNIT, rel=1e-12)
    # Nothing above the entry before the gap: the entry bar's high, 100, is 0 R (the open, 98,
    # is past the stop and never above the entry).
    first = one([(100, 100, 100, 100), (100, 100, 99.9, 99.9), (98, 103, 97, 102)])
    assert first.mfe_held[0] == pytest.approx(0.0, abs=1e-12)


def test_neither_exits_at_the_horizon_close_and_a_short_window_is_open() -> None:
    rows = [(100, 100, 100, 100), (100, 100.5, 99.5, 100.2), (100.2, 100.6, 99.6, 100.4)]
    p = one(rows, h=2)
    assert p.code.tolist() == [sh.NEITHER]
    assert p.r_gross[0] == pytest.approx((1.004 - 1) / UNIT, rel=1e-12)
    assert one(rows, h=3).code.tolist() == [sh.OPEN]  # bar 3 is not there yet


def test_costs_follow_the_engine() -> None:
    rows = [(100, 100, 100, 100), (100, 101, 99.5, 100.5), (100.5, 102.5, 100, 102)]
    half = np.full(3, 1e-4)
    p = one(
        rows, costs=sh.Costs(commission=0.001, slippage=0.0005, half_open=half, half_close=half)
    )
    entry = 100 * (1 + 0.0005 + 1e-4)
    out = 100 * math.exp(0.02) * (1 - 0.0005 - 1e-4)
    want = (out - entry - 0.001 * (entry + out)) / (100 * UNIT)
    assert p.r_net[0] == pytest.approx(want, rel=1e-12)
    assert p.r_net[0] < p.r_gross[0]


def test_a_short_mirrors_the_levels() -> None:
    frame = frame_of([(100, 100, 100, 100), (100, 100.5, 97, 98)])
    p = sh.play(frame, np.full(2, SIGMA), np.array([0]), 2.0, 1.0, 5, "short", sh.Costs())
    assert p.code.tolist() == [sh.TARGET]
    # A short's R: (E - X) / (S - E) with X = E e^{-0.02}, S = E e^{0.01}.
    assert p.r_gross[0] == pytest.approx((1 - math.exp(-0.02)) / (math.exp(0.01) - 1), rel=1e-12)


def test_a_firing_counts_only_once_the_previous_one_exited() -> None:
    p = sh.Played(
        bar=np.array([0, 1, 2, 5]),
        code=np.array([sh.TARGET, sh.STOP, sh.STOP, sh.OPEN]),
        exit=np.array([2, 3, 4, 9]),
        r_gross=np.zeros(4),
        r_net=np.zeros(4),
        p_up=np.zeros(4),
        r_net_target=np.zeros(4),
        mae=np.zeros(4),
        mfe=np.zeros(4),
        mfe_held=np.zeros(4),
        x_exit=np.zeros(4),
        x_best=np.zeros(4),
        x_worst=np.zeros(4),
        ret_net=np.zeros(4),
    )
    kept, still_open = sh.counted(p)
    assert kept.bar.tolist() == [0, 2]  # 1 starts before 0's exit; 2 on it
    assert still_open == 1


def played(codes: list[int], nets: list[float], target: float | None = None) -> sh.Played:
    """Firings with these codes and net R; ``target``: the net R the target pays (else the net)."""
    n = len(codes)
    z = np.zeros(n)
    paid = np.array(nets) if target is None else np.full(n, target)
    return sh.Played(
        np.arange(n),
        np.array(codes),
        np.arange(n),
        np.array(nets),
        np.array(nets),
        z,
        paid,
        z,
        z,
        z,
        z,
        z,
        z,
        z,
    )


def test_the_verdict_reads_the_net_break_even_and_wilson() -> None:
    s = sh.summarise(played([0, 0, 1, 1, 1], [2, 2, -1, -1, -1]), sh.sidak_z(0.95, 1), 0.1)
    assert s.break_even == pytest.approx(1 / 3)
    assert s.hit == pytest.approx(0.4)
    assert s.ci == pytest.approx((0.11762077423264794, 0.769275718723987))
    assert s.verdict == "unclear"
    assert s.points == pytest.approx(100 * (0.4 - 1 / 3))
    assert s.mean_net == pytest.approx(0.2)
    assert s.lift == pytest.approx(0.1)


@pytest.mark.parametrize(
    ("codes", "nets", "verdict"),
    [
        ([0] * 40 + [1] * 10, [1.0] * 40 + [-1.0] * 10, "above"),
        ([0] * 10 + [1] * 40, [1.0] * 10 + [-1.0] * 40, "below"),
        ([1, 1, 2], [-1.0, -1.0, -1.0], "costs"),  # the target would not pay either
        ([0, 1], [-0.1, -1.0], "costs"),  # the target's net R is a loss: no break-even
        ([3, 3], [0.1, 0.2], "none"),
    ],
)
def test_the_verdict_cases(codes: list[int], nets: list[float], verdict: str) -> None:
    assert sh.summarise(played(codes, nets), sh.sidak_z(0.95, 1), 0.0).verdict == verdict


def test_no_target_exit_yet_reads_what_the_target_would_pay() -> None:
    s = sh.summarise(played([1] * 30, [-1.0] * 30, target=2.0), sh.sidak_z(0.95, 1), 0.0)
    assert s.win_net == pytest.approx(2.0)
    assert s.break_even == pytest.approx(1 / 3)
    assert s.verdict == "below"  # Wilson's upper bound of 0/30 is 0.11


def test_sidak_widens_with_the_configurations_tried() -> None:
    assert sh.sidak_z(0.95, 1) == pytest.approx(NormalDist().inv_cdf(0.975))
    assert sh.sidak_z(0.95, 1) < sh.sidak_z(0.95, 10) < sh.sidak_z(0.95, 100)
    assert math.isfinite(sh.sidak_z(0.999999, 10_000))


def test_orb_fires_once_a_session_on_the_first_close_beyond_the_range() -> None:
    rows = [
        (100, 101, 99, 100),  # the range: bars 0 and 1 (10 minutes of 5m bars)
        (100, 100.5, 99.5, 100),
        (100, 101.5, 100, 101.2),  # the first close above 101
        (101.2, 102, 101, 101.8),  # still above: not again
        (101.8, 102, 100, 100.2),
    ]
    frame = frame_of(rows + rows, [1] * 5 + [2] * 5)
    assert np.flatnonzero(sh.orb_firings(frame, 10, "long")).tolist() == [2, 7]
    assert not sh.orb_firings(frame, 10, "short").any()
    assert not sh.orb_firings(frame_of(rows), 10, "long").any()  # no sessions: daily bars


def test_a_level_fires_on_the_cross() -> None:
    frame = frame_of([(1, 1, 1, c) for c in (9, 10, 11, 12, 9, 11)])
    assert np.flatnonzero(sh.level_firings(frame, 10, "long")).tolist() == [2, 5]
    assert np.flatnonzero(sh.level_firings(frame, 10, "short")).tolist() == [4]


def test_no_entry_in_the_last_15_minutes_or_into_the_next_session() -> None:
    # A session of 12 5m bars (an hour): the bars entering at 45 minutes or later are out.
    frame = frame_of([(100, 100, 100, 100)] * 24, [1] * 12 + [2] * 12)
    closes = np.array([3600] * 12 + [7200] * 12)
    ok = sh.eligible(frame, np.full(24, SIGMA), closes)
    # Bar t enters at bar t + 1's open, (t + 1) * 5 minutes in; the close is at 60.
    assert np.flatnonzero(ok).tolist() == [*range(8), *range(12, 20)]


def test_a_firing_still_warming_up_is_in_no_cell() -> None:
    rows = [(100, 100.5, 99.5, 100.0 + 0.1 * (i % 3)) for i in range(30)]
    frame = frame_of(rows)
    n = len(rows)
    regime = np.array([np.nan] * 5 + [1.0] * 10 + [0.0] * 15)
    rank = np.array([10.0] * 10 + [np.nan] * 5 + [60.0] * 15)
    out = sh.history(
        frame, np.full(n, SIGMA), np.ones(n, dtype=np.bool_), 0.3, 0.3, 1, "long", sh.Costs(),
        sh.sidak_z(0.95, 1), 0, regime, rank, 1, None,
    )  # fmt: skip
    counts = {(c.regime, c.high_vol): c.n for c in out.cells}
    kept = out.firings.bar
    assert counts[(1, False)] == int(((kept >= 5) & (kept < 10)).sum())  # 10-14: no percentile
    assert counts[(0, True)] == int((kept >= 15).sum())
    assert sum(counts.values()) == int((kept >= 5).sum()) - int(((kept >= 10) & (kept < 15)).sum())
    assert counts[(1, False)] > 0
    assert counts[(0, True)] > 0
