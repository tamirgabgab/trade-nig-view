"""The forecast indicator (B7b) against the Phase 3 forecast's own path, origin by origin.

The golden model refits on the same schedule (each period's first bar) and forecasts every bar with
``horizon_forecast`` (the scenarios built one origin at a time) and ``samples``: the indicator's
schedule, its causality and its vectorised count must give the same numbers. The model's own
mathematics (the ridge, the HAR scale, the scenarios) has its golden tests in F1."""

from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis import forecast as fc
from app.indicators.catalog import CATALOG
from app.indicators.forecast_signal import LAGS, RIDGE
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import compare, golden_frames
from tests.golden.test_golden_bands_oscillators import HOURLY, hourly_frame

_ALL = {
    **{k: v.take(slice(0, 1500)) for k, v in golden_frames().items()},
    **{f"1h/{k}": hourly_frame(p).take(slice(0, 1500)) for k, p in HOURLY.items()},
}
#: Long enough for a fit (60 training rows and the features' 22 bars): the short fixtures left out.
FRAMES = {k: v for k, v in _ALL.items() if len(v) >= 200}


def golden_origins(frame: BarFrame, period: str) -> list[int]:
    """The refit origins as a scalar loop: the bars whose session day, ISO week or calendar month
    differs from the bar before."""
    days = frame.session if frame.session is not None else frame.time // 86_400
    origins: list[int] = []
    last: object = None
    for k, d in enumerate(days.tolist()):
        day = date(1970, 1, 1) + timedelta(days=int(d))
        key = d if period == "day" else day.isocalendar()[:2] if period == "week" else day.month
        key = (key, day.year) if period == "month" else key
        if key != last:
            origins.append(k)
            last = key
    return origins


def golden_forecast(
    frame: BarFrame, h: int, every: str, window: int
) -> tuple[list[float], list[float]]:
    d = fc.design(frame, LAGS, [h])
    settings = fc.Params(window=window, ridge=RIDGE, lags=LAGS)
    p_up: list[float] = []
    expected: list[float] = []
    fits: dict[int, fc.Fit | None] = {}
    starts = golden_origins(frame, every)
    for t in range(len(frame)):
        origin = max(a for a in starts if a <= t)
        if origin not in fits:
            fits[origin] = fc.fit(d, h, origin, "c", settings)
        f = fits[origin]
        loc, scale = fc.location_and_scale(f, d, np.array([t])) if f is not None else (None, None)
        if f is None or loc is None or scale is None or not np.isfinite(loc[0, 1]):
            p_up.append(math.nan)
            expected.append(math.nan)
            continue
        p_up.append(fc.horizon_forecast(f, d, t, h).p_up * 100)
        expected.append(100 * float(fc.samples(f, loc[0], float(scale[0]))[:, 1].mean()))
    return p_up, expected


@pytest.mark.parametrize(
    ("h", "every", "window"), [(5, "month", 500), (1, "day", 60), (12, "week", 250)]
)
@pytest.mark.parametrize("data", sorted(FRAMES))
def test_forecast_matches_the_phase3_path(
    h: int, every: str, window: int, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    out = CATALOG["forecast"].run(frame, {"horizon": h, "refit": every, "window": window})
    want_p, want_e = golden_forecast(frame, h, every, window)
    probability = compare(out["p_up"], want_p)
    stats = compare(out["expected"], want_e)
    assert probability.compared > 0
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "forecast",
            "params": f"h={h} refit={every} window={window}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )
