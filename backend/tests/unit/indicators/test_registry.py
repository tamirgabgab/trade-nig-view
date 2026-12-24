"""Registry contract: every spec is complete, its params validate, its learn page exists."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from app.indicators.catalog import CATALOG, get_spec
from app.indicators.registry import (
    IndicatorSpec,
    InvalidParamsError,
    ParamSpec,
    ParamValue,
    UnknownIndicatorError,
    _check_number,  # pyright: ignore[reportPrivateUsage]
    length_lookback,
    resolve_params,
)
from app.models.bars import BarFrame
from tests.golden.beta_model import frame_of, planted

DOCS = Path(__file__).resolve().parents[4] / "docs" / "indicators"
SPECS = sorted(CATALOG.values(), key=lambda s: s.id)


def clean_frame(n: int = 600) -> BarFrame:
    """Hourly-like bars, 7 per session (so session-anchored indicators have values), each with
    its order flow (buy, sell and unclassified volume: the order-flow indicator has values) and
    its auctions (the auction-volume indicator's sizes) and its headline count (the news
    indicator's, from the second bar: the first has no window)."""
    rng = np.random.default_rng(3)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    frame = BarFrame.from_columns(
        time=np.arange(n) * 3_600,
        open=close + 0.1,
        high=close + 1.0,
        low=close - 1.0,
        close=close,
        volume=np.full(n, 1000.0),
    ).with_session(np.arange(n, dtype=np.int64) // 7)
    return replace(
        frame,
        flow=rng.integers(1, 400, (n, 3)).astype(np.float64),
        auction=rng.integers(1, 400, (n, 4)).astype(np.float64),
        news=np.concatenate([[np.nan], rng.poisson(2.0, n - 1).astype(np.float64)]),
    )


#: Outputs that are all ``NaN`` while their switch is off (the defaults): RSI smoothing and bands.
SWITCHED_OFF = {
    ("rsi", "rsi_ma"),
    ("rsi", "bb_upper"),
    ("rsi", "bb_lower"),
    ("espp_price", "rsu"),
    # Not switched off but empty: 600 hourly bars span less than the one-month minimum lookback.
    ("espp_price", "price"),
    ("espp_price", "effective"),
    # QB6: no anchor placed yet (the default), and the RS slope while the ratio is shown.
    ("avwap", "vwap"),
    ("rel_strength", "slope"),
}
#: Warm-up depends on the data (first bar of the second period), declared 0: only "no earlier".
#: (and the forecast: its first fit with 60 training rows falls on a refit origin)
DATA_DEPENDENT_WARMUP = {
    "prev_hlc",
    "opening_range",
    "forecast",
    "residual_mr",
    "rvol",
    "supertrend",
}
#: Empty again at each session's start by design (the range's own bars: not known yet); the
#: s-score exists only where the residual mean-reverts.
SESSION_GAPS = {"opening_range", "residual_mr", "supertrend"}
#: Empty where its input is flat over the window, by design (LK3's Stochastic RSI: with short
#: lengths the RSI often sits at 100 or 0 for a few bars, a range of 0).
FLAT_GAPS = {"stoch_rsi"}
#: One line per state (LK2's Squeeze dots, LK3's Chandelier Exit stops): each shows only where its
#: state holds, so it has gaps and may start before or after the warm-up; it is checked against
#: the state instead (tests/property/test_lk2_properties.py, test_lk3_properties.py).
SPARSE_LINES = {
    ("squeeze", "on"),
    ("squeeze", "mixed"),
    ("squeeze", "off"),
    ("chandelier", "long"),
    ("chandelier", "short"),
}
#: Reads other symbols' bars (QB1): run with planted benchmarks.
PEERS = {"residual_mr", "beta_vs", "corr_vs", "rel_strength", "rotation"}
#: One bar of each hour of the day every 24 bars: 600 bars hold 25 of each, so RVOL over 30 of
#: them has no value yet (empty, not wrong).
SHORT_HISTORY = {"rvol"}


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_spec_is_complete(spec: IndicatorSpec) -> None:
    assert spec.id == spec.id.lower()
    assert spec.outputs  # params may be empty (OBV)
    assert (DOCS / f"{spec.learn_slug}.md").is_file(), "learn-page stub missing"
    for p in spec.params:
        assert p.label
        if p.type in ("int", "float"):
            assert isinstance(p.default, int | float)
            assert p.min is not None
            assert p.max is not None
            assert p.min <= p.default <= p.max
        if p.type in ("enum", "source"):
            assert p.default in p.options
        if p.type == "bool":
            assert isinstance(p.default, bool)
    for o in spec.outputs:
        assert o.color.startswith("#")
        assert len(o.color) == 7


def with_length(spec: IndicatorSpec, length: int) -> dict[str, ParamValue]:
    """Defaults with every ``*length*`` input set to ``length`` (clamped to its minimum) and an
    integer ``offset`` of 2, where the spec has those inputs."""
    params = spec.defaults()
    for p in spec.params:
        if p.type == "int" and "length" in p.name:
            params[p.name] = max(length, int(p.min or 1))
        elif p.name == "offset" and p.type == "int":
            params[p.name] = 2
    return params


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
@pytest.mark.parametrize("length", [1, 5, 30])
def test_warmup_matches_the_nan_prefix(spec: IndicatorSpec, length: int) -> None:
    """``warmup`` is where the output that starts last starts; every line output starts no later
    and has no gaps after its start. Markers are sparse by design and only must not start
    earlier; optional outputs that are switched off are all ``NaN``. A data-dependent warm-up only
    must not be later than the first value."""
    params = with_length(spec, length)
    frame, peers = clean_frame(), None
    if spec.id in PEERS:
        y, m, s = planted(600, 3)
        frame, peers = frame_of(y), {"SPY": frame_of(m), "XLK": frame_of(s)}
        params["benchmark"] = "XLK"
    outputs = spec.run(frame, params, peers=peers)
    warmup = spec.warmup(params)
    starts: list[int] = []
    for o in spec.outputs:
        values = outputs[o.name]
        valid = np.flatnonzero(~np.isnan(values))
        if (spec.id, o.name) in SPARSE_LINES:
            continue
        if o.plot == "markers":
            assert valid.size == 0 or valid[0] >= warmup
            continue
        if (spec.id, o.name) in SWITCHED_OFF:
            assert valid.size == 0, o.name
            continue
        if valid.size == 0 and spec.id in SHORT_HISTORY:
            continue
        start = int(valid[0])
        assert spec.id in SESSION_GAPS | FLAT_GAPS or not np.isnan(values[start:]).any(), o.name
        if spec.id in DATA_DEPENDENT_WARMUP:
            assert start >= warmup, o.name
            continue
        assert start <= warmup, o.name
        starts.append(start)
    if starts:  # an all-markers spec (pivots) has no line to start
        assert max(starts) == warmup


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
@pytest.mark.parametrize("bars", [0, 1])
def test_a_young_symbol_has_no_values_not_a_failure(spec: IndicatorSpec, bars: int) -> None:
    """A stock listed this month has no closed bar on 1M: every reader of the indicator gets
    empty columns (LK16: Squeeze raised, and took a screener's whole run down with it)."""
    out = spec.run(clean_frame().take(slice(0, bars)), spec.defaults())
    assert {name: len(values) for name, values in out.items()} == dict.fromkeys(
        (o.name for o in spec.outputs), bars
    )


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_enum_option_labels_match_options(spec: IndicatorSpec) -> None:
    for p in spec.params:
        if p.option_labels:
            assert len(p.option_labels) == len(p.options)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.id)
def test_requires_names_an_earlier_switch(spec: IndicatorSpec) -> None:
    earlier: dict[str, ParamSpec] = {}
    for p in spec.params:
        if p.requires is not None:
            switch = earlier[p.requires]
            assert switch.type == "bool" or "none" in switch.options
        earlier[p.name] = p


def test_defaults_are_filled_in_and_values_coerced() -> None:
    spec = get_spec("ema")
    assert resolve_params(spec, {}) == {"source": "close", "length": 9, "offset": 0}
    assert resolve_params(spec, {"length": 20.0})["length"] == 20
    assert isinstance(resolve_params(spec, {"length": 20.0})["length"], int)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"length": 0}, ">= 1"),
        ({"length": 5001}, "<= 5,000"),
        ({"length": 10**400}, "finite"),  # float() overflowed past Claude's repair round (V4-6)
        ({"length": 2.5}, "integer"),
        ({"length": True}, "integer"),
        ({"length": "9"}, "integer"),
        ({"offset": -1}, ">= 0"),
        ({"source": "volume"}, "one of"),
        ({"source": 3}, "one of"),
        ({"colour": "red"}, "Unknown parameter"),
    ],
)
def test_invalid_params_are_rejected(raw: dict[str, object], message: str) -> None:
    with pytest.raises(InvalidParamsError, match=message):
        resolve_params(get_spec("sma"), raw)


def test_unknown_indicator() -> None:
    with pytest.raises(UnknownIndicatorError, match="nope"):
        get_spec("nope")


def test_lookback_contract() -> None:
    assert length_lookback({"length": 9}) == 250
    assert length_lookback({"length": 20, "offset": 400}) == 500
    assert length_lookback({"fast_length": 9, "slow_length": 40}) == 1000
    assert length_lookback({"source": "close"}) == 250


def test_a_limit_in_a_message_is_shown_exactly() -> None:
    # LP11: 2 decimals read "must be <= 10.00, got 10.00" and the compact count "7.26B" for a
    # time; a refusal names the limit and the value as given, grouped.
    mult = ParamSpec("mult", "float", 2.0, "Mult", min=0.1, max=10.0)
    length = ParamSpec("length", "int", 14, "Length", min=1, max=5000)
    anchor = ParamSpec("anchor", "time", 0, "Anchor", min=0, max=7_258_118_400)
    with pytest.raises(InvalidParamsError, match=r"'mult' must be <= 10, got 10\.000001$"):
        _check_number(mult, 10.000001)
    with pytest.raises(InvalidParamsError, match=r"'mult' must be >= 0\.1, got 0\.05$"):
        _check_number(mult, 0.05)
    with pytest.raises(InvalidParamsError, match=r"'length' must be <= 5,000, got 5,001$"):
        _check_number(length, 5001)
    with pytest.raises(InvalidParamsError, match=r"'length' must be >= 1, got 0$"):
        _check_number(length, 0)
    with pytest.raises(
        InvalidParamsError, match=r"'anchor' must be <= 7,258,118,400, got 7,258,118,401$"
    ):
        _check_number(anchor, 7_258_118_401)
