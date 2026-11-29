"""The forecast indicator: one fit a refit block, nothing before the first fit, the drift seen."""

from __future__ import annotations

import numpy as np

from app.analysis.synthetic import Scenario, synthetic_bars
from app.indicators.catalog import CATALOG
from app.indicators.forecast_signal import refit_spans

FORECAST = CATALOG["forecast"]


def test_nothing_before_the_first_fit_with_60_rows() -> None:
    frame = synthetic_bars(Scenario.RANDOM_WALK, 1, 400)
    out = FORECAST.run(frame, {"horizon": 5, "refit": "month", "window": 500})
    first = int(np.flatnonzero(~np.isnan(out["p_up"]))[0])
    assert first in [a for a, _ in refit_spans(frame, "month")]  # a month's first bar
    assert first >= 60 + 5  # 60 training rows whose 5-bar outcome is known
    assert not np.isnan(out["p_up"][first:]).any()


def test_the_value_does_not_depend_on_where_the_bars_start() -> None:
    frame = synthetic_bars(Scenario.REGIMES, 3, 1500)
    params = {"horizon": 5, "refit": "week", "window": 250}
    full = FORECAST.run(frame, params)["p_up"]
    late = FORECAST.run(frame.take(slice(400, None)), params)["p_up"]
    # From the first week that starts in the later bars, plus the training bars before it.
    np.testing.assert_array_equal(late[400:], full[800:])


def test_a_drift_up_raises_the_probability() -> None:
    up = synthetic_bars(Scenario.UPTREND, 1, 2000)
    walk = synthetic_bars(Scenario.RANDOM_WALK, 1, 2000)
    params = {"horizon": 5, "refit": "month", "window": 500}
    p_up = np.nanmean(FORECAST.run(up, params)["p_up"])
    p_walk = np.nanmean(FORECAST.run(walk, params)["p_up"])
    assert p_up > 55 > p_walk


def test_the_window_limits_the_training_rows() -> None:
    frame = synthetic_bars(Scenario.REGIMES, 2, 1200)
    narrow = FORECAST.run(frame, {"horizon": 5, "refit": "month", "window": 60})["p_up"]
    wide = FORECAST.run(frame, {"horizon": 5, "refit": "month", "window": 1000})["p_up"]
    both = ~np.isnan(narrow) & ~np.isnan(wide)
    assert both.sum() > 500
    assert not np.allclose(narrow[both], wide[both])
