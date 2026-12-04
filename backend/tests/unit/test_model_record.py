"""AG5 (ADR 0095): a model's daily returns by hand: each day's last bar, the first from the
capital, the symbols' mean on the days that have one."""

from __future__ import annotations

import numpy as np
import pytest

from app.agent.record import combined, daily


def test_each_day_from_its_last_bar() -> None:
    days = np.array([10, 10, 11, 13, 13, 13])
    equity = np.array([101.0, 102.0, 99.0, 100.0, 98.0, 103.0])
    got = daily(days, equity, 100.0)
    assert list(got) == [10, 11, 13]
    assert got[10] == pytest.approx(0.02)
    assert got[11] == pytest.approx(99 / 102 - 1)
    assert got[13] == pytest.approx(103 / 99 - 1)
    assert daily(np.array([], dtype=np.int64), np.array([]), 100.0) == {}


def test_the_mean_of_the_symbols_that_have_a_day() -> None:
    days, returns = combined([{1: 0.01, 2: 0.03}, {2: -0.01, 3: 0.05}])
    assert days == [1, 2, 3]
    assert returns == pytest.approx([0.01, 0.01, 0.05])
