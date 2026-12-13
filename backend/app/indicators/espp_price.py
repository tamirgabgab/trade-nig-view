r"""ESPP price: what an employee stock purchase plan would pay at every bar, with its lookback.

Every bar :math:`t` is a purchase day whose offering started :math:`L` calendar months earlier
(a rolling window, ``docs/ES_PLAN.md``). With discount :math:`d` and source :math:`S`:

.. math::
   P_t = (1-d)\cdot\min(S_{t-L},\,S_t)

* :math:`S_{t-L}` is the source of the last bar at or before the time :math:`L` calendar months
  before bar :math:`t` (its UTC time; the day of the month clamped to the month's end, so 31 Aug
  less 6 months is 28/29 Feb, at the same time of day). Every interval uses the same rule.
* ``NaN`` while no bar lies at or before that time (the warm-up: :math:`L` months of bars).
  An interval whose history is shorter than :math:`L` months (1m, usually) is ``NaN`` throughout.
* The effective discount :math:`1 - P_t/S_t \ge d` (more when the lookback helped).
* ``source``: ``close``, ``open``, ``hl2`` :math:`=\frac{H+L}{2}` or ``oc2`` :math:`=\frac{O+C}{2}`
  (``oc2`` is local to this indicator).

**The RSU line** (``rsu_line``, off by default): :math:`A_t`, the mean of ``rsu_source`` over the
30 trading days before bar :math:`t`'s day, that day excluded: the section 102 work-income value of
a grant on that day (``equity_rules.REFERENCE_DAYS``). It reads daily bars on every interval: the
symbol's own, given by the compute endpoint (``IndicatorSpec.with_daily``), or else the chart's
bars grouped by day (identical on daily bars and, with whole sessions, on intraday ones; on weekly
or monthly bars, as the backtester and the alerts read them, each bar counts as a day). A day's
``close`` is its last bar's close, ``open`` its first bar's open, ``hl2`` its range's middle and
``oc2`` the mean of the two. ``NaN`` until 30 earlier days exist.

Causal: :math:`P_t` reads bars :math:`t` and :math:`t-L` only, :math:`A_t` only days before bar
:math:`t`'s. The history needed is time, not a bar count, so the endpoint loads it all (as OBV).
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.obv import WHOLE_HISTORY
from app.indicators.registry import ComputeFn, IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.planner.equity_rules import REFERENCE_DAYS

SOURCES = ("close", "open", "hl2", "oc2")
SOURCE_LABELS = ("Close", "Open", "(H+L)/2", "(O+C)/2")


def espp_source(frame: BarFrame, name: str) -> FloatArray:
    """The source series: ``close``, ``open``, ``hl2`` or ``oc2`` :math:`=\\frac{O+C}{2}`."""
    if name == "oc2":
        return (frame.open + frame.close) / 2.0
    return core.source(frame, name)


def add_months(time: IntArray, months: int) -> IntArray:
    """UTC epoch seconds ``months`` calendar months after each ``time`` (before it when
    negative), the day clamped to the target month's last day, the time of day kept."""
    t = np.asarray(time, dtype=np.int64)
    month = t.astype("datetime64[s]").astype("datetime64[M]")
    month_start = month.astype("datetime64[s]").astype(np.int64)
    offset = t - month_start
    day, time_of_day = offset // SECONDS_PER_DAY, offset % SECONDS_PER_DAY
    target = month + np.timedelta64(months, "M")
    target_start = target.astype("datetime64[s]").astype(np.int64)
    days_in_target = (
        (target + np.timedelta64(1, "M")).astype("datetime64[s]").astype(np.int64) - target_start
    ) // SECONDS_PER_DAY
    return target_start + np.minimum(day, days_in_target - 1) * SECONDS_PER_DAY + time_of_day


def espp_price(
    time: IntArray, source: FloatArray, discount: float, months: int
) -> tuple[FloatArray, FloatArray]:
    """:math:`P_t` and the effective discount :math:`1-P_t/S_t` (fractions; ``NaN`` in warm-up)."""
    s = core.as_float(source)
    price, effective = core.nan_like(s), core.nan_like(s)
    if len(s) == 0:
        return price, effective
    back = np.searchsorted(time, add_months(time, -months), side="right") - 1
    ok = back >= 0
    price[ok] = (1.0 - discount) * np.minimum(s[back[ok]], s[ok])
    with np.errstate(divide="ignore", invalid="ignore"):
        effective[ok] = 1.0 - price[ok] / s[ok]
    return price, effective


def _day_numbers(frame: BarFrame) -> IntArray:
    """Each bar's day: ``frame.session`` for intraday bars, else the UTC date."""
    return frame.time // SECONDS_PER_DAY if frame.session is None else frame.session


def daily_values(frame: BarFrame, source: str) -> tuple[IntArray, FloatArray]:
    """Each day's number and its ``source`` value, from the bars of ``frame`` grouped by day."""
    days = _day_numbers(frame)
    if len(days) == 0:
        return days, core.as_float(frame.close)
    first = np.concatenate(([True], days[1:] != days[:-1]))
    starts = np.flatnonzero(first)
    ends = np.append(starts[1:], len(days)) - 1
    open_, close = frame.open[starts], frame.close[ends]
    values = {
        "close": close,
        "open": open_,
        "hl2": (np.maximum.reduceat(frame.high, starts) + np.minimum.reduceat(frame.low, starts))
        / 2.0,
        "oc2": (open_ + close) / 2.0,
    }[source]
    return days[starts], core.as_float(values)


def rsu_reference(bar_days: IntArray, days: IntArray, values: FloatArray) -> FloatArray:
    """:math:`A_t`: the mean of ``values`` over the ``REFERENCE_DAYS`` days before each bar's day
    (``days`` increasing; ``NaN`` with fewer earlier days)."""
    out = np.full(len(bar_days), np.nan, dtype=np.float64)
    n = REFERENCE_DAYS
    if len(values) < n:
        return out
    sums = np.concatenate(([0.0], np.cumsum(values)))
    before = np.searchsorted(days, bar_days, side="left")  # days strictly before the bar's
    ok = before >= n
    # Each window summed from the prefix sums of exact float64 values (30 terms, no drift issue).
    out[ok] = (sums[before[ok]] - sums[before[ok] - n]) / n
    return out


def _compute(frame: BarFrame, params: Params, daily: BarFrame | None) -> dict[str, FloatArray]:
    source = espp_source(frame, str(params["source"]))
    price, effective = espp_price(
        frame.time, source, float(params["discount"]) / 100.0, int(params["lookback_months"])
    )
    out = {"price": price, "effective": effective, "source": source}
    if params["rsu_line"]:
        days, values = daily_values(frame if daily is None else daily, str(params["rsu_source"]))
        out["rsu"] = rsu_reference(_day_numbers(frame), days, values)
    else:
        out["rsu"] = core.nan_like(price)
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    """The outputs with the RSU line read from ``frame``'s own bars grouped by day."""
    return _compute(frame, params, None)


def with_daily(daily: BarFrame) -> ComputeFn:
    """The compute function over the symbol's own daily bars (the RSU line's days)."""
    return lambda frame, params: _compute(frame, params, daily)


def _source_param(name: str, label: str, requires: str | None = None) -> ParamSpec:
    return ParamSpec(
        name,
        "enum",
        "close",
        label,
        options=SOURCES,
        option_labels=SOURCE_LABELS,
        requires=requires,
    )


SPEC = IndicatorSpec(
    id="espp_price",
    higher_interval=False,
    version=1,
    name="ESPP Price",
    short_name="ESPP",
    category="structure",
    overlay=True,
    inputs=("open", "high", "low", "close"),
    params=(
        ParamSpec("discount", "float", 15.0, "Discount %", min=0, max=50, step=0.5),
        ParamSpec("lookback_months", "int", 6, "Lookback (months)", min=1, max=60, step=1),
        _source_param("source", "Source"),
        ParamSpec("rsu_line", "bool", False, "RSU grant value line"),
        _source_param("rsu_source", "RSU source", requires="rsu_line"),
    ),
    outputs=(
        OutputSpec(
            "price",
            "ESPP price",
            "line",
            "#7E57C2",
            line_width=2,
            style={
                "line_style": "dashed",
                "fill_to": "source",
                "fill": "rgba(126, 87, 194, 0.10)",
            },
        ),
        OutputSpec(
            "effective",
            "Effective discount",
            "line",
            "#7E57C2",
            style={"display": "legend", "format": "fraction"},
        ),
        OutputSpec("source", "Source", "line", "#7E57C2", style={"display": "none"}),
        OutputSpec(
            "rsu",
            "RSU grant value",
            "line",
            "#00897B",
            line_width=1,
            style={"line_style": "dotted"},
            requires="rsu_line",
        ),
    ),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="espp-price",
    description=(
        "What an ESPP pays at each bar: the discount off the lower of the price now and the price"
        " the lookback's months ago; optionally an RSU grant's 30-day value."
    ),
    lookback=lambda _p: WHOLE_HISTORY,
    with_daily=with_daily,
    needs_daily=lambda p: bool(p["rsu_line"]),
)
