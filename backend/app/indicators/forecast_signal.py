r"""Forecast: the probability that the close rises over the next ``h`` bars, and the expected
return, from the OHLC forecast of Phase 3 (``app.analysis.forecast``, model C: ridge regression of
the scaled targets with a HAR scale) refitted on the past only.

Refit origins are the first bars of each session, week or month (``refit``): calendar origins, so
a value does not depend on where the bars it is computed on start. At each origin :math:`T` the
model for horizon :math:`h` is fitted on the training rows :math:`s` with :math:`s + h \le T` (the
outcome known at :math:`T`), the last ``window`` of them; every bar :math:`t` from :math:`T` to
the next origin is forecast with that fit and its own features (bars :math:`\le t`). With the
fit's residuals :math:`e_j` of the return target, the location :math:`\mu_t` and the scale
:math:`s_t`:

.. math:: P^{up}_t = \frac{100}{J}\sum_{j=1}^{J} \mathbf{1}\big[\mu_t + e_j > 0\big], \qquad
   E_t = 100\, s_t \Big(\mu_t + \frac{1}{J}\sum_j e_j\Big)

(:math:`E_t` in percent, a log return). A bar before the first fit with 60 training rows, or with
a feature not yet defined, is ``NaN``. The value at :math:`t` uses bars :math:`\le t` only: the
fit uses outcomes up to :math:`T \le t`, the features bars up to :math:`t`.
"""

from __future__ import annotations

import numpy as np

from app.analysis import forecast as fc
from app.indicators import core
from app.indicators.obv import WHOLE_HISTORY
from app.indicators.prev_hlc import period_keys
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray

#: Model C's settings (Phase 3's defaults): the ridge penalty and the lagged bars of features.
RIDGE = 100.0
LAGS = 3


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    h = int(params["horizon"])
    p_up, expected = core.nan_like(frame.close), core.nan_like(frame.close)
    if len(frame) == 0:
        return {"p_up": p_up, "expected": expected}
    d = fc.design(frame, LAGS, [h])
    settings = fc.Params(window=int(params["window"]), ridge=RIDGE, lags=LAGS)
    for origin, end in refit_spans(frame, str(params["refit"])):
        f = fc.fit(d, h, origin, "c", settings)
        if f is None:
            continue
        at = np.arange(origin, end)
        loc, scale = fc.location_and_scale(f, d, at)
        resid = f.residuals[:, 1]  # the return target's
        mu = loc[:, 1]
        ok = np.isfinite(mu) & np.isfinite(scale)
        p_up[at[ok]] = (resid[None, :] > -mu[ok, None]).mean(axis=1) * 100
        expected[at[ok]] = 100 * scale[ok] * (mu[ok] + resid.mean())
    return {"p_up": p_up, "expected": expected}


def refit_spans(frame: BarFrame, period: str) -> list[tuple[int, int]]:
    """(first bar, end) of each session, week or month of ``frame``: the refit origins."""
    days = frame.session if frame.session is not None else frame.time // 86_400
    keys = period_keys(days, period)
    starts: list[int] = np.flatnonzero(np.concatenate(([True], keys[1:] != keys[:-1]))).tolist()
    return list(zip(starts, [*starts[1:], len(frame)], strict=True))


SPEC = IndicatorSpec(
    id="forecast",
    version=1,
    name="Forecast: P(up) and expected return",
    short_name="Forecast",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(
        ParamSpec("horizon", "int", 5, "Horizon, bars", min=1, max=60, step=1),
        ParamSpec(
            "refit",
            "enum",
            "month",
            "Refit every",
            options=("day", "week", "month"),
            option_labels=("Session", "Week", "Month"),
        ),
        ParamSpec("window", "int", 500, "Training bars", min=fc.MIN_TRAIN, max=5000, step=10),
    ),
    outputs=(
        OutputSpec("p_up", "P(up) %", "line", "#2962FF"),
        OutputSpec("expected", "Expected return %", "histogram", "#FF9800"),
    ),
    warmup=lambda p: fc.MIN_TRAIN + int(p["horizon"]),
    compute=compute,
    learn_slug="forecast-probability",
    description="The forecast's probability that the close rises over the horizon, and its "
    "expected return, refitted on the past only.",
    # A fit needs its period's first bar and the training bars before it: a month of minute bars
    # is thousands of bars, so the whole history (as Previous HLC).
    lookback=lambda _p: WHOLE_HISTORY,
    levels=(50.0,),
)
