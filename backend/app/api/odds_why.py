"""The Odds tab's "why" card (DT12, ADR 0132; ``app.analysis.why``): DT11's probability as its
terms, its calibration map and the threshold, and what would change the decision: one input at a
time (exact), and the last bar's close or range (a grid and a bisection on a hypothetical last
bar). Only the last bar's inputs are recomputed: the fitted model, its map and the drawing's exits
in sigmas stay as they are (none of them reads the last bar). Nothing here moves a DT11 number.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import replace
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis import calibration as cb
from app.analysis import odds
from app.analysis import setup_history as sh
from app.analysis import why as wy
from app.analysis.volatility import unit_volatility
from app.api.setup_history import Drawn, SetupSpec
from app.indicators.catalog import CATALOG
from app.indicators.forecast_signal import refit_spans
from app.models.bars import BarFrame, FloatArray
from app.models.settings import WhySettings

SourceId = Literal["forecast", "meta_label", "regime", "setup", "session", "residual"]
Shown = Literal["fraction", "ratio", "flag"]

#: Each raw column: its source, its label, how it is shown, and its raw range (where a solution
#: may lie); a probability's raw value is its logit (shown as the probability).
COLUMNS: tuple[tuple[SourceId, str, Shown, float, float], ...] = (
    ("forecast", "P(up)", "fraction", wy.LOGIT_LO, wy.LOGIT_HI),
    ("meta_label", "P(earn)", "fraction", wy.LOGIT_LO, wy.LOGIT_HI),
    ("regime", "Variance-ratio z", "ratio", -math.inf, math.inf),
    ("regime", "Volatility rank", "fraction", 0.0, 1.0),
    ("setup", "Fired here", "flag", 0.0, 1.0),
    ("setup", "Hit rate (Laplace)", "fraction", 0.0, 1.0),
    ("session", "Session gone", "fraction", 0.0, 1.0),
    ("session", "(Session gone - 1/2)^2", "ratio", 0.0, 0.25),
    ("residual", "s-score", "ratio", -math.inf, math.inf),
)
#: Each source's first column.
FIRST = tuple(i for i, c in enumerate(COLUMNS) if i == 0 or COLUMNS[i - 1][0] != c[0])
LOGIT_COLUMNS = frozenset({0, 1})
#: The sources whose inputs read the last bar's prices.
PRICED: frozenset[SourceId] = frozenset({"forecast", "regime", "setup", "residual"})
FLAG_COLUMN = 4
SESSION = (6, 7)
RESIDUAL = 8
#: Bars kept before the forecast's last refit: its training window (500), the horizon and a
#: margin for its lagged and HAR features (22 bars); the regime's need about 280.
F1_WINDOW = 500
TAIL_MARGIN = 64
REGIME_TAIL = 600
#: The forecast indicator's longest horizon (``forecast``'s param).
FORECAST_MAX_H = 60


def shown(column: int, raw: float) -> float:
    """A raw value as the screen shows it: a probability for a logit column."""
    if column in LOGIT_COLUMNS and math.isfinite(raw):
        return 1 / (1 + math.exp(-raw))
    return raw


class TermOut(BaseModel):
    source: SourceId
    column: str
    shown: Shown
    value: float | None = Field(description="The input now, as shown (null: unknown)")
    x: float = Field(description="Standardised: (raw - mean) / deviation; 0 when unknown")
    beta: float
    term: float = Field(description="beta * x, its share of the log-odds")


class FlagOut(BaseModel):
    source: SourceId
    gamma: float
    unknown: bool
    term: float = Field(description="gamma when unknown, else 0")


class MapOut(BaseModel):
    kind: Literal["isotonic", "platt"]
    a: float | None = Field(description="Platt: p = sigmoid(a logit(p_raw) + b)")
    b: float | None
    s0: float | None = Field(description="Isotonic: the knots around p_raw (s0, g0) to (s1, g1)")
    s1: float | None
    g0: float | None
    g1: float | None


class Band(BaseModel):
    """Where the decision flips: at ``lo`` (equal to ``hi``), or anywhere on a flat step; null:
    no end that side (JSON has no infinity)."""

    lo: float | None
    hi: float | None

    @classmethod
    def of(cls, lo: float, hi: float) -> Band:
        return cls(lo=lo if math.isfinite(lo) else None, hi=hi if math.isfinite(hi) else None)


class InputOut(BaseModel):
    source: SourceId
    column: str
    shown: Shown
    value: float | None
    status: Literal["solved", "none", "toggle", "unknown", "zero"]
    bands: list[Band] = Field(description="Where p meets the threshold, as shown, in range")
    toggled: float | None = Field(description="A flag: p with it toggled")
    why: str | None


class FlipOut(BaseModel):
    before: float = Field(description="The last value with the decision of now")
    at: float = Field(description="The first with the other decision (within the tolerance)")


class SearchOut(BaseModel):
    what: Literal["close", "range"]
    value: float = Field(description="Now: the close, or the wicks' multiple (1)")
    low: float = Field(description="The searched range")
    high: float
    tolerance: float
    below: FlipOut | None
    above: FlipOut | None
    notes: list[str] = Field(description="What the search holds fixed")


class OddsExplain(BaseModel):
    intercept: float
    terms: list[TermOut]
    flags: list[FlagOut]
    log_odds: float = Field(description="The sum of the terms")
    p_raw: float = Field(description="sigmoid(log_odds), before the calibration")
    calibration: MapOut
    p: float
    threshold: float = Field(description="Break-even before costs, 1 / (1 + R)")
    reaches: bool = Field(description="p at or above the threshold")
    crossing: Literal["point", "range", "always", "never"]
    log_odds_star: Band | None = Field(description="The log-odds where p meets the threshold")
    inputs: list[InputOut]
    searches: list[SearchOut]


# --- the map -----------------------------------------------------------------------------------


def map_step(cal: cb.Calibrator, p_raw: float) -> MapOut:
    if isinstance(cal.model, cb.Platt):
        return MapOut(
            kind="platt", a=cal.model.a, b=cal.model.b, s0=None, s1=None, g0=None, g1=None
        )
    x, y = cal.model.x, cal.model.y
    if p_raw <= x[0] or p_raw >= x[-1]:  # flat beyond the ends: the end knot, twice
        i = j = 0 if p_raw <= x[0] else len(x) - 1
    else:
        j = int(np.searchsorted(x, p_raw, side="right"))
        i = j - 1
    return MapOut(
        kind="isotonic",
        a=None,
        b=None,
        s0=float(x[i]),
        s1=float(x[j]),
        g0=float(y[i]),
        g1=float(y[j]),
    )


# --- one input ----------------------------------------------------------------------------------


def _band(
    q: Callable[[float], float],
    roots: list[float],
    dom: tuple[float, float],
    star: tuple[float, float],
) -> list[tuple[float, float]]:
    """The parts of ``dom`` where ``star[0] <= q <= star[1]``: between the sorted ``roots`` (and
    the ends) by each piece's middle, and every root alone."""
    pts = sorted({dom[0], dom[1], *wy.in_range(roots, *dom)})
    out: list[tuple[float, float]] = []
    for a, b in itertools.pairwise(pts):
        mid = (
            (a + b) / 2
            if math.isfinite(a) and math.isfinite(b)
            else (b - 1 if math.isfinite(b) else a + 1 if math.isfinite(a) else 0.0)
        )
        if star[0] <= q(mid) <= star[1]:
            out.append((a, b))
    for r in wy.in_range(roots, *dom):
        if not any(a <= r <= b for a, b in out):
            out.append((r, r))
    return sorted(out)


def _poly_roots(c2: float, c1: float, c0: float, star: tuple[float, float]) -> list[float]:
    return [r for s in star if math.isfinite(s) for r in wy.quadratic_roots(c2, c1, c0 - s)]


def inputs(
    t: wy.Terms, star: tuple[float, float] | None, cal: cb.Calibrator, threshold: float
) -> list[InputOut]:
    """Each kept column's value where p meets the threshold, the others held (module docstring of
    ``app.analysis.why``)."""
    out: list[InputOut] = []
    by_source: dict[int, list[wy.Term]] = {}
    for term in t.terms:
        by_source.setdefault(term.source, []).append(term)
    unknown = {f.source for f in t.flags if f.unknown}
    total = t.log_odds
    for k, cols in by_source.items():
        first = FIRST[k]
        for term in cols:
            col = first + term.column
            source, label, kind, lo_raw, hi_raw = COLUMNS[col]
            base = InputOut(
                source=source,
                column=label,
                shown=kind,
                value=None if k in unknown else shown(col, term.raw),
                status="solved",
                bands=[],
                toggled=None,
                why=None,
            )
            if k in unknown:
                out.append(
                    base.model_copy(
                        update={"status": "unknown", "why": "unknown now: its flag term instead"}
                    )
                )
                continue
            if col == SESSION[1]:
                continue  # solved with the session's share gone
            pair = [x.beta for x in cols] if col == SESSION[0] else [term.beta]
            if not any(pair):
                out.append(base.model_copy(update={"status": "zero", "why": "its weight is 0"}))
                continue
            mu, sd = term.mean, term.scale
            if col == FLAG_COLUMN:
                other = 1.0 - term.raw
                moved = total - term.value + term.beta * (other - mu) / sd
                p = float(cal(np.array([1 / (1 + math.exp(-moved))]))[0])
                out.append(base.model_copy(update={"status": "toggle", "toggled": p}))
                continue
            if star is None:
                out.append(
                    base.model_copy(
                        update={"status": "none", "why": _never_or_always(cal, threshold)}
                    )
                )
                continue
            if col == SESSION[0]:  # L(f) = c2 f^2 + c1 f + c0 through f and (f - 1/2)^2
                sq = next(x for x in cols if x.column == 1)
                c2 = sq.beta / sq.scale
                c1 = term.beta / sd - c2
                rest = total - term.value - sq.value
                c0 = rest + c2 * 0.25 - term.beta * mu / sd - sq.beta * sq.mean / sq.scale
            else:  # L(r) = c1 r + c0
                c2, c1 = 0.0, term.beta / sd
                c0 = total - term.value - term.beta * mu / sd
            roots = _poly_roots(c2, c1, c0, star)

            def q(f: float, c2: float = c2, c1: float = c1, c0: float = c0) -> float:
                return c2 * f * f + c1 * f + c0

            bands = _band(q, roots, (lo_raw, hi_raw), star)
            out.append(
                base.model_copy(
                    update={
                        "status": "solved" if bands else "none",
                        "bands": [Band.of(shown(col, a), shown(col, b)) for a, b in bands],
                        "why": None if bands else "no value in its range reaches the threshold",
                    }
                )
            )
    return out


def _never_or_always(cal: cb.Calibrator, threshold: float) -> str:
    kind = wy.crossing(cal, threshold).kind
    return (
        "every log-odds reaches the threshold: the map never falls under it"
        if kind == "always"
        else "no log-odds reaches the threshold: the map stays under it"
    )


# --- the hypothetical last bar ------------------------------------------------------------------


def moved_bar(past: BarFrame, close: float | None = None, wicks: float | None = None) -> BarFrame:
    """``past`` with its last bar's close moved (the open kept, the high and the low stretched to
    hold it) or its wicks times ``wicks`` (the open and the close kept); unchanged at 1 or at its
    own close."""
    o, h, lo, c = (float(getattr(past, k)[-1]) for k in ("open", "high", "low", "close"))
    if close is not None and close != c:
        h, lo, c = max(h, close), min(lo, close), close
    if wicks is not None and wicks != 1:
        top, bottom = max(o, c), min(o, c)
        h, lo = top + wicks * (h - top), bottom - wicks * (bottom - lo)

    def last(a: FloatArray, v: float) -> FloatArray:
        out = a.copy()
        out[-1] = v
        return out

    adj = past.adj_close[-1] * c / past.close[-1]
    return replace(
        past,
        high=last(past.high, h),
        low=last(past.low, lo),
        close=last(past.close, c),
        adj_close=last(past.adj_close, adj),
    )


def tail_start(past: BarFrame, h: int) -> int:
    """The first bar of a tail whose last bar's inputs equal the whole frame's: the forecast's
    last refit's training window and the regime's windows."""
    first = refit_spans(past, "month")[-1][0] if len(past) else 0
    return max(0, min(first - h - F1_WINDOW - TAIL_MARGIN, len(past) - REGIME_TAIL))


def origin_row(
    d: Drawn,
    past: BarFrame,
    h: int,
    row: FloatArray,
    enters: Callable[[BarFrame, BarFrame], bool] | None,
    setup: SetupSpec | None,
    kept: frozenset[SourceId] = PRICED,
) -> FloatArray:
    """The raw columns of ``past``'s last bar (a hypothetical one), the rest as ``row`` (the
    meta-label and the session clock do not read prices, a source not ``kept`` is not read by
    the model); bars before it as ``d.past``."""
    out = row.copy()
    tail = past.take(slice(tail_start(past, h), len(past)))
    if "forecast" in kept and h <= FORECAST_MAX_H:
        f1 = CATALOG["forecast"].run(tail, {"horizon": h})
        out[0] = cb.logit(f1["p_up"][-1:] / 100)[0]
    if "regime" in kept:
        out[2] = CATALOG["variance_ratio"].run(tail)["z"][-1]
        out[3] = CATALOG["hv_percentile"].run(tail)["rank"][-1] / 100
    if "residual" in kept and d.residual is not None:
        out[RESIDUAL] = d.residual(tail)[-1]
    if d.fired is None or "setup" not in kept:
        return out
    fired = d.fired.copy()
    if setup is not None and setup.kind == "orb":
        fired[-1] = sh.orb_firings(past, setup.minutes, d.side)[-1]
    elif setup is not None and setup.kind == "level" and setup.level is not None:
        fired[-1] = sh.level_firings(past, setup.level, d.side)[-1]
    elif enters is not None:
        fired[-1] = enters(past, d.past)
    sigma = d.sigma.copy()
    sigma[-1] = unit_volatility(tail)[-1]
    ok = sh.eligible(past, sigma, d.closes, d.last)
    played = sh.play(
        past, sigma, np.flatnonzero(fired & ok), d.kt, d.ks, h, d.side, sh.Costs(), d.last
    )
    played, _ = sh.counted(played)
    hit = (played.code == sh.TARGET) | (played.code == sh.STOP) | (played.code == sh.BOTH)
    played = played.take(hit)
    out[4] = float(fired[-1])
    win = (played.code == sh.TARGET).astype(np.float64)
    out[5] = odds.setup_rate(len(past), played.exit, win)[-1]
    return out


def searches(
    d: Drawn,
    h: int,
    row: FloatArray,
    p_of: Callable[[FloatArray], float],
    threshold: float,
    reaches_now: bool,
    cfg: WhySettings,
    enters: Callable[[BarFrame, BarFrame], bool] | None,
    setup: SetupSpec | None,
    tick: float,
    kept: frozenset[SourceId],
) -> list[SearchOut]:
    """The nearest close and the nearest wicks' multiple that flip the decision, each alone; with
    no kept input that reads the price, p does not move and nothing is searched."""
    notes = [
        "the model, its map and the exits in sigmas as fitted; only the last bar's inputs "
        "are recomputed"
    ]
    if setup is not None and setup.kind == "strategy" and enters is None:
        notes.append("the strategy decides on other bars: its flag is kept")
    elif enters is not None:
        notes.append("the strategy reruns on the moved bar; its context bars are not moved")

    def decide(past: BarFrame) -> bool:
        return wy.reaches(p_of(origin_row(d, past, h, row, enters, setup, kept)), threshold)

    close = float(d.past.close[-1])
    width = cfg.close_sigmas * d.sigma0 * math.sqrt(h)

    def by_close(x: float) -> bool:
        return decide(moved_bar(d.past, close=x))

    def by_wicks(x: float) -> bool:
        return decide(moved_bar(d.past, wicks=x))

    plans: list[
        tuple[Literal["close", "range"], float, float, float, float, Callable[[float], bool]]
    ]
    plans = [
        ("close", close, close * math.exp(-width), close * math.exp(width), tick, by_close),
        ("range", 1.0, 0.0, cfg.range_max, cfg.range_tolerance, by_wicks),
    ]
    out: list[SearchOut] = []
    if not kept:
        notes = ["no input the model keeps reads the price: neither changes p"]
    for what, value, lo, hi, tol, move in plans:
        below = above = None
        if kept:
            below = wy.scan(move, value, lo, reaches_now, cfg.steps, tol)
            above = wy.scan(move, value, hi, reaches_now, cfg.steps, tol)
        out.append(
            SearchOut(
                what=what,
                value=value,
                low=lo,
                high=hi,
                tolerance=tol,
                below=None if below is None else FlipOut(before=below.before, at=below.at),
                above=None if above is None else FlipOut(before=above.before, at=above.at),
                notes=notes,
            )
        )
    return out


def explain(
    d: Drawn,
    h: int,
    row: FloatArray,
    current: odds.Now,
    threshold: float,
    cfg: WhySettings,
    enters: Callable[[BarFrame, BarFrame], bool] | None,
    setup: SetupSpec | None,
) -> OddsExplain | None:
    """The card of the probability now; None with no probability (the response says why)."""
    stack, cal = current.refit.stack, current.calibrator
    if stack is None or cal is None or not math.isfinite(current.p):
        return None
    t = wy.terms(stack, row)
    log_odds = t.log_odds
    c = wy.crossing(cal, threshold)
    star = (c.lo, c.hi) if c.kind in ("point", "range") else None

    def source(k: int) -> SourceId:
        return COLUMNS[FIRST[k]][0]

    def p_of(r: FloatArray) -> float:
        return float(cal(stack.predict(r[None, :]))[0])

    now = wy.reaches(current.p, threshold)
    kept = PRICED.intersection(source(x.source) for x in t.terms)  # the inputs that read prices
    tick = 10.0**-d.info.decimals
    return OddsExplain(
        intercept=t.intercept,
        terms=[
            TermOut(
                source=source(x.source),
                column=COLUMNS[FIRST[x.source] + x.column][1],
                shown=COLUMNS[FIRST[x.source] + x.column][2],
                value=shown(FIRST[x.source] + x.column, x.raw) if math.isfinite(x.raw) else None,
                x=x.x,
                beta=x.beta,
                term=x.value,
            )
            for x in t.terms
        ],
        flags=[
            FlagOut(source=source(f.source), gamma=f.gamma, unknown=f.unknown, term=f.value)
            for f in t.flags
        ],
        log_odds=log_odds,
        p_raw=current.raw,
        calibration=map_step(cal, current.raw),
        p=current.p,
        threshold=threshold,
        reaches=now,
        crossing=c.kind,
        log_odds_star=None if star is None else Band.of(*star),
        inputs=inputs(t, star, cal, threshold),
        searches=searches(d, h, row, p_of, threshold, now, cfg, enters, setup, tick, kept),
    )
