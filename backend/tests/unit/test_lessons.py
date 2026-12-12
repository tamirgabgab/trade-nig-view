"""The journal's lessons (LP4, ADR 0153): a hand-computed table, the family's flag against
``evaluation.fdr``, the minimum, the permutation test's properties and the exchange's clock."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import lessons as ls
from app.backtest.evaluation import fdr

Z = 1.959963984540054
#: target 2R, stop, stop, neither +0.5R, target 2R, stop
X = np.array([2.0, -1.0, -1.0, 0.5, 2.0, -1.0])
HIT = np.array([1, 0, 0, -1, 1, 0])


def ts(*args: int) -> int:
    return int(datetime(*args, tzinfo=UTC).timestamp())


def test_a_summary_computed_by_hand() -> None:
    s = ls.summary(X[:3], HIT[:3], Z)
    assert (s.count, s.hits, s.sided, s.total) == (3, 1, 3, 0.0)
    assert s.hit == pytest.approx(1 / 3, rel=1e-12)
    assert (s.low, s.high) == pytest.approx((0.06149194472039621, 0.7923403991979522), rel=1e-12)
    assert s.mean == 0.0
    other = ls.summary(X[3:], HIT[3:], Z)  # the neither is in the R, not in the hit rate
    assert (other.count, other.hits, other.sided) == (3, 1, 2)
    assert other.hit == 0.5
    assert (other.low, other.high) == pytest.approx(
        (0.09453120573423074, 0.9054687942657693), rel=1e-12
    )
    assert (other.mean, other.total) == (0.5, 1.5)


def test_a_summary_with_no_side_has_no_hit_rate() -> None:
    s = ls.summary(np.array([0.3]), np.array([-1]), Z)
    assert (s.count, s.sided, s.hit, s.low, s.high, s.mean, s.total) == (
        1, 0, None, None, None, 0.3, 0.3,
    )  # fmt: skip


def test_the_table_cell_by_cell() -> None:
    members = np.array([[1, 1, 1, 0, 0, 0], [1, 0, 0, 0, 0, 0], [0] * 6], dtype=np.bool_)
    a, b, c = ls.compare(X, HIT, members, 3, Z, 0.1, "bh", 200, 0)
    assert a.count == 3
    assert a.tagged == ls.summary(X[:3], HIT[:3], Z)
    assert a.other == ls.summary(X[3:], HIT[3:], Z)
    assert a.p is not None
    assert 1 / 201 <= a.p <= 1
    assert a.q == pytest.approx(a.p)  # alone in the family
    # under the minimum: no number, no test, out of the family
    assert (b.count, b.tagged, b.p, b.q, b.flag) == (1, None, None, None, None)
    assert b.other == ls.summary(X[1:], HIT[1:], Z)
    assert (c.count, c.tagged, c.p) == (0, None, None)


def test_the_other_side_under_the_minimum_has_no_test() -> None:
    members = np.array([[1, 1, 1, 1, 1, 0]], dtype=np.bool_)
    (a,) = ls.compare(X, HIT, members, 2, Z, 0.1, "bh", 200, 0)
    assert a.tagged is not None
    assert (a.other, a.p, a.flag) == (None, None, None)


def test_the_flag_is_the_familys_bh_not_each_p_alone() -> None:
    p = np.array([0.04, 0.5, 0.6, 0.7, 0.8, np.nan])
    diff = np.array([-1.0, 1, 1, 1, 1, 1])
    q, flags = ls.flags(p, diff, 0.1, "bh")
    np.testing.assert_allclose(q[:5], fdr(p[:5]), rtol=0, atol=0)
    assert np.isnan(q[5])
    assert flags == [None] * 6  # 0.04 alone looks worse; its q is 0.2
    q, flags = ls.flags(np.array([0.001, 0.002, 0.5, np.nan]), np.array([-1.0, 2, 1, 1]), 0.1, "bh")
    np.testing.assert_allclose(q[:3], fdr(np.array([0.001, 0.002, 0.5])))
    assert flags == ["worse", "better", None, None]
    _, by = ls.flags(np.array([0.001, 0.002, 0.5]), np.array([-1.0, 2, 1]), 0.1, "by")
    assert by[:2] == ["worse", "better"]


def test_the_table_flags_what_fdr_keeps_of_its_own_p() -> None:
    rng = np.random.default_rng(3)
    x = np.concatenate([rng.normal(-1, 0.3, 20), rng.normal(0.5, 0.3, 60)])
    hit = (x > 0).astype(np.int64)
    members = np.zeros((4, 80), dtype=np.bool_)
    members[0, :20] = True  # clearly worse
    members[1:, 20:] = rng.random((3, 60)) < 0.5  # noise
    rows = ls.compare(x, hit, members, 5, Z, 0.1, "bh", 1000, 0)
    p = np.array([r.p for r in rows], dtype=np.float64)
    kept = fdr(p) <= 0.1
    assert [r.flag is not None for r in rows] == kept.tolist()
    assert rows[0].flag == "worse"


def test_the_permutation_p_is_fixed_by_its_seed_and_in_range() -> None:
    members = np.array([[1, 1, 1, 0, 0, 0]], dtype=np.bool_)
    one = ls.permutation_p(X, members, 500, 7)
    assert one == ls.permutation_p(X, members, 500, 7)
    assert 1 / 501 <= one[0] <= 1


def test_the_draws_in_chunks_are_the_draws_at_once() -> None:
    """Over CHUNK draws the shuffles come in parts: still in range and fixed by the seed."""
    members = np.array([[1, 1, 1, 0, 0, 0]], dtype=np.bool_)
    one = ls.permutation_p(X, members, 1001, 5)
    assert one == ls.permutation_p(X, members, 1001, 5)
    assert 1 / 1002 <= one[0] <= 1


def test_another_tag_does_not_move_a_tags_p() -> None:
    a = np.array([[1, 1, 1, 0, 0, 0]], dtype=np.bool_)
    both = np.vstack([a, np.array([[0, 1, 0, 1, 0, 1]], dtype=np.bool_)])
    assert ls.permutation_p(X, a, 300, 1)[0] == ls.permutation_p(X, both, 300, 1)[0]


def test_two_sided_a_tag_and_its_complement_share_their_p() -> None:
    a = np.array([[1, 1, 1, 0, 0, 0], [0, 0, 0, 1, 1, 1]], dtype=np.bool_)
    p = ls.permutation_p(X, a, 400, 2)
    assert p[0] == p[1]


def test_a_tag_far_from_the_rest_has_the_least_p() -> None:
    x = np.array([-1.0] * 10 + [2.0] * 10)
    members = np.array([[True] * 10 + [False] * 10])
    # 2 of C(20, 10) = 184756 orders are as far: none of seed 1's 999 draws, so (1 + 0) / 1000
    assert ls.permutation_p(x, members, 999, 1)[0] == pytest.approx(1 / 1000)


@settings(max_examples=40, deadline=None)
@given(st.lists(st.sampled_from([-1.0, 1.0, 2.0]), min_size=4, max_size=30), st.integers(0, 99))
def test_equal_rs_tie_and_the_p_is_one(values: list[float], seed: int) -> None:
    """Exact ties (R is discrete) count as at least as far: a tag holding the mean has p 1."""
    x = np.array(values * 2)
    members = np.array([[True] * len(values) + [False] * len(values)])
    assert ls.permutation_p(x, members, 100, seed)[0] == 1.0


def test_the_heatmap_hides_a_cell_under_the_minimum() -> None:
    weekday, hour = np.array([3, 3, 3, 0]), np.array([15, 15, 15, 9])
    cells = ls.heatmap(weekday, hour, np.array([1.0, -1.0, 2.0, 5.0]), 3)
    assert cells == [
        ls.Cell(weekday=0, hour=9, count=1, mean=None),
        ls.Cell(weekday=3, hour=15, count=3, mean=2 / 3),
    ]


def test_a_thursday_1530_in_new_york_is_thursday_15_in_winter_and_summer() -> None:
    winter, summer = ts(2026, 12, 10, 20, 30), ts(2026, 7, 9, 19, 30)  # EST, EDT
    assert ls.slot(winter, "America/New_York") == (3, 15)
    assert ls.slot(summer, "America/New_York") == (3, 15)


def test_tel_aviv_in_its_own_clock_on_a_sunday() -> None:
    assert ls.slot(ts(2026, 12, 13, 8, 30), "Asia/Jerusalem") == (6, 10)


def test_an_american_evening_after_utc_midnight_keeps_its_american_day() -> None:
    late = ts(2026, 11, 20, 1, 30)  # a bar closing Thursday 20:30 in New York
    assert ls.day_of(late, "America/New_York") == "2026-11-19"
    assert ls.day_of(late, "UTC") == "2026-11-20"


def test_a_crypto_day_closing_at_midnight_keeps_its_own_day() -> None:
    assert ls.day_of(ts(2026, 11, 11), "UTC") == "2026-11-10"  # the bar of 10 November
    assert ls.day_of(ts(2026, 11, 20, 21), "America/New_York") == "2026-11-20"  # 16:00


def test_each_day_sums_its_r_and_keeps_its_decisions() -> None:
    got = ls.days(["2026-11-19", "2026-11-18", "2026-11-19"], np.array([1.0, -1.0, 0.5]),
                  ["a", "b", "c"])  # fmt: skip
    assert got == [
        ls.Day(day="2026-11-18", count=1, total=-1.0, ids=("b",)),
        ls.Day(day="2026-11-19", count=2, total=1.5, ids=("a", "c")),
    ]
