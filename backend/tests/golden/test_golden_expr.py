"""Every function, operator and logic word of the expression language against its scalar golden
model (``expr_models``) on every bar of every golden data set (``rtol=1e-9, atol=1e-12``, NaN at
the same places): on prices, on an oscillator, and on a series with NaNs in the middle (a log of
a difference that turns negative), so warm-ups and NaN windows are checked, never filled in.
The user's one line fires on the bars NT2's "Moving averages lined up" template does."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis.expr_eval import Context, compile_expression
from app.data.trading_calendar import NYSE_FROM, nyse_days_off, sessions
from app.indicators.catalog import CATALOG
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from tests.golden import expr_models as g
from tests.golden.harness import compare, golden_frames

FRAMES = golden_frames()

Golden = Callable[[dict[str, list[float]]], list[float]]


def _ctx(frame: BarFrame, calendar: str = "weekdays") -> Context:
    return Context(frame, lambda i, p: CATALOG[i].run(frame, p), calendar)


def _inputs(frame: BarFrame) -> dict[str, list[float]]:
    close = [float(v) for v in frame.close]
    rsi = [float(v) for v in CATALOG["rsi"].run(frame, {"length": 14})["rsi"]]
    low10 = g.lowest(close, 10)
    gap = [c / m - 1.01 for c, m in zip(close, low10, strict=True)]
    return {
        "close": close,
        "open": [float(v) for v in frame.open],
        "rsi": rsi,
        "holey": g.elementwise("log", gap),  # NaN where close is within 1% of its 10-bar low
        "sma20": [float(v) for v in CATALOG["sma"].run(frame, {"length": 20})["ma"]],
        "sma50": [float(v) for v in CATALOG["sma"].run(frame, {"length": 50})["ma"]],
    }


def _above(x: list[float], level: float) -> list[float]:
    return g.compare(">", x, [level] * len(x))


def _three(v: dict[str, list[float]], name: str) -> list[list[float]]:
    """The gates' three conditions, the last one undecided on many bars."""
    return [_above(v[name], 50), g.rising(v[name], 1), _above(v["holey"], 0)]


HOLEY = "log(close / lowest(close, 10) - 1.01)"
CASES: list[tuple[str, Golden]] = []
for name, src in (("close", "close"), ("rsi", "rsi(14)"), ("holey", HOLEY)):
    CASES.extend([
        (f"lag({src}, 3)", lambda v, n=name: g.lag(v[n], 3)),
        (f"lag({src}, 0)", lambda v, n=name: v[n]),
        (f"change({src}, 5)", lambda v, n=name: g.change(v[n], 5)),
        (f"pct({src}, 2)", lambda v, n=name: g.pct(v[n], 2)),
        (f"mean({src}, 7)", lambda v, n=name: g.mean(v[n], 7)),
        (f"mean({src}, 1)", lambda v, n=name: g.mean(v[n], 1)),
        (f"std({src}, 20)", lambda v, n=name: g.std(v[n], 20)),
        (f"std({src}, 1)", lambda v, n=name: g.std(v[n], 1)),
        (f"zscore({src}, 30)", lambda v, n=name: g.zscore(v[n], 30)),
        (f"highest({src}, 12)", lambda v, n=name: g.highest(v[n], 12)),
        (f"lowest({src}, 12)", lambda v, n=name: g.lowest(v[n], 12)),
        (f"slope({src}, 9)", lambda v, n=name: g.slope(v[n], 9)),
        (f"slope({src}, 2)", lambda v, n=name: g.slope(v[n], 2)),
        (f"abs({src} - 50)", lambda v, n=name: g.elementwise("abs", [x - 50 for x in v[n]])),
        (f"sqrt({src} - 50)", lambda v, n=name: g.elementwise("sqrt", [x - 50 for x in v[n]])),
        (f"log({src})", lambda v, n=name: g.elementwise("log", v[n])),
        (f"rising({src}, 4)", lambda v, n=name: g.rising(v[n], 4)),
        (f"falling({src}, 1)", lambda v, n=name: g.falling(v[n], 1)),
        (f"cross_above({src}, lowest({src}, 5) * 1.02)",
         lambda v, n=name: g.cross(v[n], [x * 1.02 for x in g.lowest(v[n], 5)], above=True)),
        (f"cross_below({src}, highest({src}, 5) * 0.98)",
         lambda v, n=name: g.cross(v[n], [x * 0.98 for x in g.highest(v[n], 5)], above=False)),
        (f"mean(std({src}, 5), 3)", lambda v, n=name: g.mean(g.std(v[n], 5), 3)),
        (f"sign({src} - 50)", lambda v, n=name: g.elementwise("sign", [x - 50 for x in v[n]])),
        (f"sign(change({src}, 1))",
         lambda v, n=name: g.elementwise("sign", g.change(v[n], 1))),
        (f"percentile_rank({src}, 50)", lambda v, n=name: g.percentile_rank(v[n], 50)),
        (f"percentile_rank({src}, 1)", lambda v, n=name: g.percentile_rank(v[n], 1)),
        (f"clip({src}, 40, 60)", lambda v, n=name: g.clip(
            v[n], [40.0] * len(v[n]), [60.0] * len(v[n]))),
        (f"clip({src}, sma(20), sma(50))", lambda v, n=name: g.clip(v[n], v["sma20"], v["sma50"])),
        (f"within({src} > 50, 4)", lambda v, n=name: g.within(_above(v[n], 50), 4)),
        (f"within({src} > 50, 1)", lambda v, n=name: _above(v[n], 50)),
        (f"count(rising({src}, 1), 10)", lambda v, n=name: g.count(g.rising(v[n], 1), 10)),
        (f"count({src} > 0, 1)", lambda v, n=name: _above(v[n], 0)),
        (f"bars_since({src} > 50)", lambda v, n=name: g.bars_since(_above(v[n], 50))),
        (f"bars_since(rising({src}, 1), 3)",
         lambda v, n=name: g.bars_since(g.rising(v[n], 1), 3)),
        (f"rising({src}, 3) then falling({src}, 1) within 5",
         lambda v, n=name: g.then(g.rising(v[n], 3), g.falling(v[n], 1), 5)),
        (f"rising({src}, 3) then falling({src}, 1) within 1 then rising({src}, 1) within 8",
         lambda v, n=name: g.then(
             g.then(g.rising(v[n], 3), g.falling(v[n], 1), 1), g.rising(v[n], 1), 8)),
        (f"held({src} > 50, 4)", lambda v, n=name: g.held(_above(v[n], 50), 4)),
        (f"held({src} > 50, 1)", lambda v, n=name: _above(v[n], 50)),
        (f"schmitt({src}, 50, 48)", lambda v, n=name: g.schmitt(v[n], 50, 48)),
        (f"schmitt({src}, 48, 50, 3)", lambda v, n=name: g.schmitt(v[n], 48, 50, 3)),
        (f"schmitt(change({src}, 1), -0.5, 0.25, 7)",
         lambda v, n=name: g.schmitt(g.change(v[n], 1), -0.5, 0.25, 7)),
        (f"{src} > 50 then rising({src}, 1) within 3 to 9",
         lambda v, n=name: g.then(_above(v[n], 50), g.rising(v[n], 1), 9, 3)),
        (f"rising({src}, 1) then falling({src}, 1) within 2 to 6 while {src} > 49",
         lambda v, n=name: g.then(
             g.rising(v[n], 1), g.falling(v[n], 1), 6, 2, _above(v[n], 49))),
        (f"rose({src} > 50) then rising({src}, 1) within 20 while {src} > 49 or {HOLEY} > -4",
         lambda v, n=name: g.then(
             g.rose(_above(v[n], 50)), g.rising(v[n], 1), 20, 1,
             g.kleene_or([_above(v[n], 49), _above(v["holey"], -4)]))),
        (f"value_when(rose({src} > 50), close)",
         lambda v, n=name: g.value_when(g.rose(_above(v[n], 50)), v["close"])),
        (f"value_when(falling({src}, 3), rising({src}, 1), 6)",
         lambda v, n=name: g.value_when(g.falling(v[n], 3), g.rising(v[n], 1), 6)),
        *((f"{f}(fell({src} > 50), {src}, {m})",
           lambda v, n=name, f=f, m=m: getattr(g, f)(g.fell(_above(v[n], 50)), v[n], m))
          for f in ("highest_since", "lowest_since") for m in (1, 2, 7, 8, 100)),
        (f"count_since(rising({src}, 1), fell({src} > 50))",
         lambda v, n=name: g.count_since(g.rising(v[n], 1), g.fell(_above(v[n], 50)))),
        (f"toggle(rising({src}, 1), falling({src}, 4), 9)",
         lambda v, n=name: g.toggle(g.rising(v[n], 1), g.falling(v[n], 4), 9)),
        (f"latch({src} > 52, {src} < 48)",
         lambda v, n=name: g.latch(_above(v[n], 52), g.compare("<", v[n], [48.0] * len(v[n])))),
        *((f'latch(rising({src}, 1), {HOLEY} > -4, 5, "{both}")',
           lambda v, n=name, both=both: g.latch(
               g.rising(v[n], 1), _above(v["holey"], -4), 5, both))
          for both in ("reset", "set", "toggle")),
        *((f"at_least({k}, {src} > 50, rising({src}, 1), {HOLEY} > 0)",
           lambda v, n=name, k=k: g.at_least(k, _three(v, n))) for k in (1, 2, 3)),
        (f"score({src} > 50, 2, rising({src}, 1), 0.7, {HOLEY} > 0, 0.1)",
         lambda v, n=name: g.score(_three(v, n), (2, 0.7, 0.1))),
        *((f"score({src} > 50, 2, rising({src}, 1), 0.7, {HOLEY} > 0, {w}) {op} {k}",
           lambda v, n=name, w=w, o=op, k=k: g.reaches(o, _three(v, n), (2, 0.7, w), k))
          for op in ("<", "<=", ">", ">=", "==", "!=")
          for w, k in ((0.1, 0.8), (-1.5, 0.5), (0.1, 2.7), (-1.5, -1.5))),
        (f"0.8 <= score({src} > 50, 2, rising({src}, 1), 0.7, {HOLEY} > 0, 0.1)",
         lambda v, n=name: g.reaches(">=", _three(v, n), (2, 0.7, 0.1), 0.8)),
        (f"if({src} > 50, sma(20), sma(50))",
         lambda v, n=name: g.choose(_above(v[n], 50), v["sma20"], v["sma50"])),
        (f"if({src} > 50, rising({src}, 1), falling({src}, 1))",
         lambda v, n=name: g.choose(_above(v[n], 50), g.rising(v[n], 1), g.falling(v[n], 1))),
    ])  # fmt: skip
CASES.extend(
    (f"close {op} open", lambda v, o=op: g.compare(o, v["close"], v["open"]))
    for op in ("<", "<=", ">", ">=", "==", "!=")
)
CASES.extend(
    (text, lambda v, o=op, m=n, j=k: g.since(o, _above(v["holey"], -4), m, j))
    for op, flipped in (
        ("<", ">"), ("<=", ">="), (">", "<"), (">=", "<="), ("==", "=="), ("!=", "!="),
    )
    for n, k in ((5, 3), (5, 5), (5, 6), (100, 10))
    for text in (
        f"bars_since({HOLEY} > -4, {n}) {op} {k}",
        f"{k} {flipped} bars_since({HOLEY} > -4, {n})",
    )
)  # fmt: skip
CASES.extend([
    ("close == close", lambda v: g.compare("==", v["close"], v["close"])),
    ("min(close, open, rsi(14))", lambda v: [
        g.NAN if not all(np.isfinite([a, b, c])) else min(a, b, c)
        for a, b, c in zip(v["close"], v["open"], v["rsi"], strict=True)]),
    ("max(close, rsi(14))", lambda v: [
        g.NAN if not all(np.isfinite([a, b])) else max(a, b)
        for a, b in zip(v["close"], v["rsi"], strict=True)]),
    ("(close - open) / (close - open)", lambda v: [
        g.NAN if a == b else 1.0 for a, b in zip(v["close"], v["open"], strict=True)]),
    ("close ** 0.5 + -close * 2", lambda v: [c**0.5 - c * 2 for c in v["close"]]),
    ("rsi(14) > 50 and " + HOLEY + " > 0", lambda v: g.kleene_and([
        g.compare(">", v["rsi"], [50.0] * len(v["rsi"])),
        g.compare(">", v["holey"], [0.0] * len(v["holey"]))])),
    ("rsi(14) > 50 or " + HOLEY + " > 0", lambda v: g.kleene_or([
        g.compare(">", v["rsi"], [50.0] * len(v["rsi"])),
        g.compare(">", v["holey"], [0.0] * len(v["holey"]))])),
    ("not " + HOLEY + " > 0", lambda v: g.kleene_not(
        g.compare(">", v["holey"], [0.0] * len(v["holey"])))),
    ("true and " + HOLEY + " > 0", lambda v: g.compare(">", v["holey"], [0.0] * len(v["holey"]))),
    ("false and " + HOLEY + " > 0", lambda v: [0.0] * len(v["holey"])),
    ("lag(rsi(14) > 50, 2)", lambda v: g.lag(g.compare(">", v["rsi"], [50.0] * len(v["rsi"])), 2)),
])  # fmt: skip


@pytest.mark.parametrize("name", sorted(FRAMES))
@pytest.mark.parametrize(("text", "golden"), CASES, ids=[c[0] for c in CASES])
def test_each_function_against_its_scalar_loop(name: str, text: str, golden: Golden) -> None:
    frame = FRAMES[name]
    got = compile_expression(text, Interval.D1)(_ctx(frame))
    compare(got, golden(_inputs(frame)))


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_days_to_against_a_day_by_day_walk(name: str) -> None:
    frame = FRAMES[name]
    days = [int(t) // SECONDS_PER_DAY for t in frame.time]
    _, first, last = sessions("nyse")
    end = days[-1] + 400
    epoch = date(1970, 1, 1)
    for kind in ("holiday", "early_close"):
        off = {
            (d.day - epoch).days
            for d in nyse_days_off(NYSE_FROM, epoch + timedelta(days=min(end, last)))
            if d.kind == kind
        }
        got = compile_expression(f'days_to("{kind}")', Interval.D1)(_ctx(frame, "nyse"))
        compare(got, g.days_to(days, off, first, last))
        other = compile_expression(f'days_to("{kind}")', Interval.D1)(_ctx(frame, "tase"))
        assert np.isnan(other).all()


USER = (
    "sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and "
    "rising(sma(50), 5) and rising(sma(200), 5)"
)


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_the_users_line_against_its_scalar_loop(name: str) -> None:
    frame = FRAMES[name]
    s = {
        n: [float(v) for v in CATALOG["sma"].run(frame, {"length": n})["ma"]] for n in (20, 50, 200)
    }
    want = g.kleene_and([
        g.compare(">", s[20], s[50]), g.compare(">", s[50], s[200]),
        g.rising(s[20], 5), g.rising(s[50], 5), g.rising(s[200], 5),
    ])  # fmt: skip
    compare(compile_expression(USER, Interval.D1)(_ctx(frame)), want)
