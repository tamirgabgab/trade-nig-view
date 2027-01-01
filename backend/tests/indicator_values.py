"""Every indicator's numbers with the version they were computed in (ADR 0332).

An account that runs is told when an indicator's version is raised, so numbers must not move under
the same one: ``tests/golden/test_indicator_versions.py`` compares them with
``fixtures/indicators.json``. A round that moves them on purpose raises the spec's ``version`` and
runs ``scripts/engine_snapshot.py --write``.

Each indicator is read as an account reads it (``IndicatorSource``), at its defaults, at shorter
lengths (ADR 0252's change moved no bar at the defaults) and at every other kind of each choice. An
output is kept as the number of its values in each block of ``BLOCK`` bars and their weighted sum,
so that a value that comes or goes in any bar moves its block, and so does one that moves by some
millionths of itself (the rounding the golden tests allow, over a block).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np

from app.backtest.signals import IndicatorSource
from app.data.universe import Universe
from app.indicators.catalog import CATALOG
from app.indicators.registry import IndicatorSpec, ParamValue
from app.models.bars import BarFrame, FloatArray, Interval
from tests.golden.harness import ATOL, RTOL, golden_frames
from tests.golden.test_golden_bands_oscillators import hourly_frame

PATH = Path(__file__).parent / "fixtures" / "indicators.json"
E2E = Path(__file__).resolve().parents[2] / "frontend" / "e2e" / "data"
AAPL = next(i for i in Universe.load(E2E / "universe.toml").symbols if i.symbol == "AAPL")
BLOCK = 50
BARS = 800  # the newest: past the longest default window (500 bars and 21 more)
#: A choice of more options than these has its last one only; the averages' are all in ``ma``.
FEW = 6

#: Every function of the expression language, and the names of a bar.
EXPRESSIONS = (
    "lag(close, 3) + change(open, 5) + pct(high, 2) + abs(low - close) + log(volume)",
    "mean(close, 7) + std(close, 20) + zscore(hl2, 30) + slope(hlc3, 9)",
    "highest(high, 12) - lowest(low, 12) + sqrt(ohlc4) + sign(change(hlcc4, 1))",
    "rising(close, 2) or falling(close, 4)",
    "cross_above(close, mean(close, 9)) or cross_below(close, mean(close, 20))",
    "min(close, open, rsi(length=14)) + max(close, ema(length=9))",
    'days_to("holiday") + 100 * days_to("early_close") + weekday + month',
    "hour * 60 + minute",
    "within(close > open, 3) and count(close > open, 10) >= 5",
    "bars_since(close > open, 20) < 2",
    "close > open then close < open within 1 to 5 while rsi(length=14) > 40",
    "if(close > open, percentile_rank(close, 50), clip(rsi(length=14), 40, 60))",
    "held(close > mean(close, 20), 3)",
    "at_least(2, close > open, rsi(length=14) > 50, volume > mean(volume, 20))",
    "score(close > open, 2, rsi(length=14) > 50, 1.5)",
    "schmitt(rsi(length=14), 60, 40)",
    "latch(close > highest(lag(high, 1), 10), close < lowest(lag(low, 1), 10))",
    "toggle(cross_above(close, mean(close, 9)), cross_below(close, mean(close, 9)))",
    "value_when(close > open, close) - lag(close, 1)",
    "highest_since(cross_above(close, mean(close, 9)), high)",
    "lowest_since(cross_above(close, mean(close, 9)), low)",
    "count_since(close > open, cross_above(close, mean(close, 9)))",
    "rose(close > open) or fell(close > mean(close, 9))",
)

Values = dict[str, dict[str, list[list[float]]]]  # of a variant, each output's blocks


@cache
def _frames() -> dict[str, tuple[Interval, BarFrame]]:
    """Daily bars and 5m bars, with the columns an indicator may read beside the prices."""
    daily = golden_frames()["data/AAPL"]
    found = {
        "1D": (Interval.D1, daily),
        "5m": (Interval.MIN5, hourly_frame(E2E / "5m" / "AAPL.csv")),
    }
    out: dict[str, tuple[Interval, BarFrame]] = {}
    for name, (interval, whole) in found.items():
        f = whole.take(slice(-BARS, None))
        up, at = (f.close > f.open).astype(np.float64), np.arange(len(f))
        flow = np.stack(
            [f.volume * (0.3 + 0.4 * up), f.volume * (0.6 - 0.4 * up), 0.1 * f.volume], 1
        )
        auction = np.stack([f.open, 0.05 * f.volume, f.close, 0.1 * f.volume * (1 + up)], 1)
        news = ((at * at) % 11 * (at % 3 == 0)).astype(np.float64)
        out[name] = (interval, replace(f, flow=flow, auction=auction, news=news))
    return out


def _variants(spec: IndicatorSpec, frame: BarFrame) -> Iterator[dict[str, ParamValue]]:
    """Its defaults; every number lower (two equal ones apart); and from there each choice another
    way, with what switches it on."""
    yield {}
    params = {p.name: p for p in spec.params}
    short: dict[str, ParamValue] = {}
    for i, p in enumerate(spec.params):
        low = p.min or 0
        if p.type == "int":
            short[p.name] = max(int(low), int(p.default) // (2 + i % 3), min(2, int(p.default)))
        elif p.type == "float":
            short[p.name] = max(float(low), 0.6 * float(p.default))
        elif p.type == "time":
            short[p.name] = int(frame.time[len(frame) // 3])
    if short:
        yield short
    for p in spec.params:
        on, above = dict(short), p
        while above.requires is not None:
            above = params[above.requires]
            on[above.name] = True if above.type == "bool" else above.options[-1]
        if p.type == "text":
            for text in EXPRESSIONS:
                yield {p.name: text}
        elif p.type == "bool":
            yield on | {p.name: not p.default}
        elif p.options:
            others = [o for o in p.options if o != p.default]
            few = len(others) <= FEW or spec.id == "ma"
            yield from (on | {p.name: o} for o in (others if few else others[-1:]))


def _blocks(x: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
    """The values in each block, their weighted sum and the sum of its terms' sizes."""
    there = np.isfinite(x)
    terms = np.where(there, x, 0.0) * (1 + np.arange(len(x)) % BLOCK)
    starts = np.arange(0, len(x), BLOCK)
    return tuple(np.add.reduceat(v, starts) for v in (there * 1.0, terms, np.abs(terms)))  # type: ignore[return-value]


def _outputs(spec: IndicatorSpec) -> Iterator[tuple[str, str, FloatArray]]:
    """Each output of each variant on each frame: its variant, its name and its values."""
    daily = golden_frames()
    for name, (interval, frame) in _frames().items():

        def peers(symbol: str, _: Interval) -> BarFrame:
            return daily.get(f"data/{symbol}", daily["data/SPY"])

        source = IndicatorSource(
            frame, interval, lambda _: BarFrame.empty(), [],
            AAPL,
            peers if interval is Interval.D1 else None,
        )  # fmt: skip
        for params in _variants(spec, frame):
            at = f"{name} {json.dumps(params, sort_keys=True)}"
            for output, values in source(spec.id, None, params).items():
                yield at, output, values


def numbers(spec: IndicatorSpec) -> Values:
    out: Values = {}
    for at, output, values in _outputs(spec):
        count, total, _ = _blocks(values)
        out.setdefault(at, {})[output] = [count.tolist(), total.tolist()]
    return out


@cache
def recorded() -> dict[str, tuple[int, Values]]:
    """Each indicator's version and numbers, as written last."""
    return {k: (v, w) for k, (v, w) in json.loads(PATH.read_text(encoding="utf-8")).items()}


def record() -> None:
    """Write them all, an indicator a line."""
    lines = (
        f"{json.dumps(k)}:{json.dumps([s.version, numbers(s)], separators=(',', ':'))}"
        for k, s in sorted(CATALOG.items())
    )
    PATH.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")


def moved(spec: IndicatorSpec) -> str | None:
    """The first output whose numbers are not the recorded ones (None: none moved): a value that
    came or went, or one further than the golden tests allow."""
    before = recorded().get(spec.id, (0, {}))[1]
    seen: dict[str, set[str]] = {}
    for at, output, values in _outputs(spec):
        seen.setdefault(at, set()).add(output)
        was = before.get(at, {}).get(output)
        if was is None:
            return f"{at}: {output} is not recorded"
        count, total, size = _blocks(values)
        same = len(was[0]) == len(count) and (count == was[0]).all()
        if not same or (np.abs(total - was[1]) > RTOL * size + ATOL * BLOCK).any():
            return f"{at}: {output}"
    gone = [at for at, outputs in before.items() if seen.get(at) != set(outputs)]
    return f"{gone[0]}: no longer computed" if gone else None
