"""DEF4 (ADR 0125): the default chart never changes a value an indicator computes.

An indicator kept in ``chart.default_chart`` goes through ``AppSettings`` (JSON in ``app.db``)
and comes back with the same params, in type and value, so the same params give the same arrays.
"""

from __future__ import annotations

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.indicators.catalog import CATALOG
from app.indicators.registry import IndicatorSpec, InvalidParamsError, ParamSpec, ParamValue
from app.models.bars import BarFrame
from app.models.settings import AppSettings


@st.composite
def bars(draw: st.DrawFn) -> BarFrame:
    """Positive OHLCV bars (low <= open, close <= high), an hour apart, in sessions."""
    n = draw(st.integers(30, 120))
    steps = draw(arrays(np.float64, n, elements=st.floats(-0.03, 0.03)))
    close = 100.0 * np.exp(np.cumsum(steps))
    wick = draw(arrays(np.float64, n, elements=st.floats(0.0, 0.02)))
    where = draw(arrays(np.float64, n, elements=st.floats(0.0, 1.0)))
    volume = draw(arrays(np.float64, n, elements=st.sampled_from([0.0, 250.0, 1e6])))
    high, low = close * (1 + wick), close * (1 - wick)
    session = np.arange(n, dtype=np.int64) // 7
    return BarFrame.from_columns(
        time=np.arange(n) * 3_600,
        open=low + where * (high - low),
        high=high,
        low=low,
        close=close,
        volume=volume,
    ).with_session(session)


def _value(draw: st.DrawFn, p: ParamSpec) -> ParamValue:
    if p.type == "bool":
        return draw(st.booleans())
    if p.options:
        return draw(st.sampled_from(p.options))
    if p.type == "int":
        lo = int(p.min) if p.min is not None else 1
        hi = int(p.max) if p.max is not None else lo + 50
        return draw(st.integers(lo, min(hi, lo + 50)))
    if p.type == "float":
        lo = p.min if p.min is not None else -10.0
        hi = p.max if p.max is not None else lo + 50
        return draw(st.floats(lo, min(hi, lo + 50), allow_nan=False, allow_subnormal=False))
    return p.default


@st.composite
def indicators(draw: st.DrawFn) -> tuple[IndicatorSpec, dict[str, ParamValue]]:
    spec = CATALOG[draw(st.sampled_from(sorted(CATALOG)))]
    return spec, {p.name: _value(draw, p) for p in spec.params}


def _saved(spec: IndicatorSpec, params: dict[str, ParamValue]) -> dict[str, ParamValue]:
    """The params after a round trip through the settings document, as JSON."""
    doc = AppSettings().model_dump(mode="json")
    doc["chart"]["default_chart"] = {
        "interval": "1D",
        "chart_type": "candles",
        "scale_mode": "normal",
        "indicators": [{"uid": f"{spec.id}-1", "id": spec.id, "params": params}],
    }
    read = AppSettings.model_validate_json(AppSettings.model_validate(doc).model_dump_json())
    assert read.chart.default_chart is not None
    return read.chart.default_chart.indicators[0].params


@settings(max_examples=80, deadline=None)
@given(indicator=indicators(), frame=bars())
def test_the_same_params_compute_the_same_values(
    indicator: tuple[IndicatorSpec, dict[str, ParamValue]], frame: BarFrame
) -> None:
    spec, params = indicator
    saved = _saved(spec, params)
    assert saved == params
    assert all(type(saved[k]) is type(v) for k, v in params.items())
    try:
        before = spec.run(frame, params)
    except InvalidParamsError:
        assume(False)
        return
    after = spec.run(frame, saved)
    for name, values in before.items():
        np.testing.assert_array_equal(after[name], values)
