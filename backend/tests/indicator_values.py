"""Every indicator's numbers with the version they were computed in (ADR 0332).

An account that runs is told when an indicator's version is raised, so numbers must not move under
the same one: ``tests/golden/test_indicator_versions.py`` compares them with
``fixtures/indicators.json``. A round that moves them on purpose raises the spec's ``version`` and
runs ``scripts/engine_snapshot.py --write``.

Each indicator is read as an account reads it (``IndicatorSource``): a reading is a frame and the
parameters, at its defaults, at shorter lengths (ADR 0252's change moved no bar at the defaults) and
at every other option of each choice. An output is kept as the number of its values in each block
of ``BLOCK`` bars and their weighted sum, so that a value that comes or goes in any bar moves its
block, and so does one that moves by some millionths of itself (the rounding the golden tests
allow, over a block).
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np

from app.backtest.signals import IndicatorSource
from app.data.universe import Universe
from app.errors import ChartLabError
from app.indicators.catalog import CATALOG
from app.indicators.registry import IndicatorSpec, ParamValue
from app.models.bars import BarFrame, FloatArray, Interval
from tests.golden.harness import ATOL, RTOL, golden_frames
from tests.golden.test_golden_bands_oscillators import hourly_frame

PATH = Path(__file__).parent / "fixtures" / "indicators.json"
E2E = Path(__file__).resolve().parents[2] / "frontend" / "e2e" / "data"
AAPL = next(i for i in Universe.load(E2E / "universe.toml").symbols if i.symbol == "AAPL")
BLOCK = 100
BARS = 800  # the newest: past the longest default window (500 bars and 21 more)

#: Every function of the expression language on prices alone, the names of a bar, and the last one
#: on other indicators: it says nothing of the language in a round that changes those (``moved``).
EXPRESSIONS = (
    "lag(close, 3) + change(open, 5) + pct(high, 2) + abs(low - close) + log(volume)",
    "mean(close, 7) + std(close, 20) + zscore(hl2, 30) + slope(hlc3, 9)",
    "highest(high, 12) - lowest(low, 12) + sqrt(ohlc4) + sign(change(hlcc4, 1))",
    "rising(close, 2) or falling(close, 4)",
    "cross_above(close, mean(close, 9)) or cross_below(close, mean(close, 20))",
    "min(close, open, hl2) + max(close, mean(close, 9))",
    'days_to("holiday") + 100 * days_to("early_close")',
    "weekday + 10 * month",
    "hour * 60 + minute",
    "within(close > open, 3) and count(close > open, 10) >= 5",
    "bars_since(close > open, 20) < 2",
    "close > open then close < open within 1 to 5 while close > mean(close, 50)",
    "if(close > open, percentile_rank(close, 50), clip(zscore(close, 14), -1, 1))",
    "held(close > mean(close, 20), 3)",
    "at_least(2, close > open, close > mean(close, 14), volume > mean(volume, 20))",
    "score(close > open, 2, close > mean(close, 14), 1.5)",
    "schmitt(zscore(close, 14), 1, -1)",
    "latch(close > highest(lag(high, 1), 10), close < lowest(lag(low, 1), 10))",
    "toggle(cross_above(close, mean(close, 9)), cross_below(close, mean(close, 9)))",
    "value_when(close > open, close) - lag(close, 1)",
    "highest_since(cross_above(close, mean(close, 9)), high)",
    "lowest_since(cross_above(close, mean(close, 9)), low)",
    "count_since(close > open, cross_above(close, mean(close, 9)))",
    "rose(close > open) or fell(close > mean(close, 9))",
    "rsi(14) + ema(9)",  # by position: a parameter's new name is no change of an expression
)

Values = dict[str, dict[str, list[list[float]]]]  # of a variant, each output's blocks


_daily = cache(golden_frames)


@cache
def _frames() -> dict[str, tuple[Interval, BarFrame]]:
    """Daily bars and 5m bars, with the columns an indicator may read beside the prices."""
    daily = _daily()["data/AAPL"]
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
    way, with what switches it on (one other benchmark: a symbol is no formula)."""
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
            yield from (on | {p.name: o} for o in others[-1 if p.name == "benchmark" else 0 :])


def _blocks(x: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
    """The values in each block, their weighted sum and the sum of its terms' sizes."""
    there = np.isfinite(x)
    terms = np.where(there, x, 0.0) * (1 + np.arange(len(x)) % BLOCK)
    starts = np.arange(0, len(x), BLOCK)
    return tuple(np.add.reduceat(v, starts) for v in (there * 1.0, terms, np.abs(terms)))  # type: ignore[return-value]


def _readings(spec: IndicatorSpec) -> list[str]:
    return [
        f"{name} {json.dumps(params, sort_keys=True)}"
        for name, (_, frame) in _frames().items()
        for params in _variants(spec, frame)
    ]


def _read(spec: IndicatorSpec, at: str) -> tuple[Mapping[str, FloatArray], list[str]]:
    """The outputs of a reading, and the other indicators an expression of it reads."""
    name, _, text = at.partition(" ")
    interval, frame = _frames()[name]

    def peers(symbol: str, _: Interval) -> BarFrame:
        return _daily().get(f"data/{symbol}", _daily()["data/SPY"])

    source = IndicatorSource(
        frame, interval, lambda _: BarFrame.empty(), [],
        AAPL,
        peers if interval is Interval.D1 else None,
    )  # fmt: skip
    return source(spec.id, None, json.loads(text)), sorted(source.used - {spec.id})


def numbers(spec: IndicatorSpec) -> Values:
    return {
        at: {
            output: [part.tolist() for part in _blocks(values)[:2]]
            for output, values in _read(spec, at)[0].items()
        }
        for at in _readings(spec)
    }


@cache
def recorded() -> dict[str, tuple[int, Values]]:
    """Each indicator's version and numbers, as written last."""
    return json.loads(PATH.read_text(encoding="utf-8"))


def record() -> None:
    """Write them all, an indicator a line."""
    lines = (
        f"{json.dumps(k)}:{json.dumps([s.version, numbers(s)], separators=(',', ':'))}"
        for k, s in sorted(CATALOG.items())
    )
    PATH.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")


def unrecorded(spec: IndicatorSpec) -> list[str]:
    """Its readings with nothing recorded, or not every output: an addition, which moves nothing."""
    _, before = recorded().get(spec.id, (0, {}))
    names = {output.name for output in spec.outputs}
    return [at for at in _readings(spec) if not names <= before.get(at, {}).keys()]


def moved(spec: IndicatorSpec) -> str | None:
    """The first recorded output whose numbers are others now (None: none): a value that came or
    went, or one further than the golden tests allow. An expression that reads an indicator which
    changed moves with it, and is no change of its own."""
    for at, outputs in recorded()[spec.id][1].items():
        try:
            now, inner = _read(spec, at)
        except ChartLabError:  # a parameter, an option or a function that is no more
            return f"{at}: no longer accepted"
        for output, was in outputs.items():
            if (output not in now or _differs(now[output], was)) and not any(map(_changed, inner)):
                return f"{at}: {output}"
    return None


def _differs(values: FloatArray, was: list[list[float]]) -> bool:
    count, total, size = _blocks(values)
    if count.tolist() != was[0]:
        return True
    return bool((np.abs(total - was[1]) > RTOL * size + ATOL * BLOCK).any())


def _changed(spec_id: str) -> bool:
    spec = CATALOG[spec_id]
    return spec.version != recorded()[spec_id][0] or moved(spec) is not None
