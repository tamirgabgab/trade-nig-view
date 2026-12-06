"""Properties of the ORB scan (DT6): with the volume off and no window the trigger is DT1's
``orb_firings`` bar for bar; a trigger is always a stage-1 candidate (closes are a necessary
condition); no lookahead (a trigger or a candidate at bar k is the same on the bars up to k)."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import orb_scan as orb
from app.analysis import setup_history as sh
from tests.golden.test_golden_orb_scan import five


@settings(max_examples=40, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from(["long", "short"]), st.sampled_from([5, 15, 30]))
def test_the_trigger_is_dt1s_orb_and_a_candidate(seed: int, side: orb.Side, minutes: int) -> None:
    f = five(seed, days=8, drop=0.05)
    got = orb.triggers(f, minutes, side)
    np.testing.assert_array_equal(got, sh.orb_firings(f, minutes, side))
    for x in (None, 1.2):
        assert not (orb.triggers(f, minutes, side, x) & ~orb.candidates(f, minutes, side)).any()


@settings(max_examples=25, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from(["long", "short"]), st.data())
def test_check_no_lookahead(seed: int, side: orb.Side, data: st.DataObject) -> None:
    f = five(seed, days=4, drop=0.05)
    full_t, full_c = orb.triggers(f, 15, side, 1.2), orb.candidates(f, 15, side)
    for k in data.draw(st.lists(st.integers(0, len(f) - 1), min_size=1, max_size=8)):
        part = f.take(slice(0, k + 1))
        assert orb.triggers(part, 15, side, 1.2)[k] == full_t[k]
        assert orb.candidates(part, 15, side)[k] == full_c[k]
