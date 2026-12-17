"""The shard split (AB1): every file in exactly one shard, the shards of about equal time."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests import shards


@settings(max_examples=60)
@given(
    st.dictionaries(st.text("abc/_.", min_size=1, max_size=8), st.floats(0, 500), max_size=60),
    st.integers(1, 8),
)
def test_each_file_lands_in_exactly_one_shard_and_none_is_far_over_the_mean(
    weights: dict[str, float], count: int
) -> None:
    shard = shards.assign(weights, count)
    assert set(shard) == set(weights)
    assert all(0 <= k < count for k in shard.values())
    loads = [sum(w for f, w in weights.items() if shard[f] == k) for k in range(count)]
    # Longest processing time first: no shard exceeds the mean by more than the heaviest file.
    heaviest = max(weights.values(), default=0.0)
    assert max(loads) <= sum(loads) / count + heaviest + 1e-9


def test_the_split_does_not_depend_on_the_order_of_the_files() -> None:
    weights = {"b.py": 3.0, "a.py": 3.0, "c.py": 1.0, "d.py": 2.0}
    assert shards.assign(weights, 2) == shards.assign(dict(reversed(weights.items())), 2)


def test_an_unmeasured_file_weighs_its_test_count() -> None:
    got = shards.weights(["a.py", "a.py", "b.py"], {"b.py": 7.0})
    assert got == {"a.py": 2 * shards.UNKNOWN_S, "b.py": 7.0}


@pytest.mark.parametrize("spec", ["0/3", "4/3", "x/3", "3"])
def test_a_bad_shard_is_refused(spec: str) -> None:
    with pytest.raises(ValueError, match=r"K/N|invalid literal"):
        shards.parse(spec)


def test_every_measured_file_still_exists() -> None:
    """A renamed or deleted file leaves a stale weight: refresh ``durations.json``."""
    root = shards.DURATIONS.parents[1]
    assert [f for f in shards.measured() if not (root / f).exists()] == []
