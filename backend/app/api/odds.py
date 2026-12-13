"""``POST /api/odds`` - one calibrated probability and conformal ranges for a Trade plan drawing
(DT11, ADR 0130; ``app.analysis.odds``, ``calibration`` and ``conformal``).

The probability that the drawing's target comes before its stop, from six sources stacked and
calibrated out of sample: the forecast's P(up) (F1), a saved model's meta-label (AG6), the regime
(G1), the History form's setup (DT1), the session clock (DT2) and the residual s-score against
SPY and the sector's ETF (QB1). Each source is read as it is: no number of theirs moves. A Run
counts no trial. Information, not a recommendation.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import date, datetime
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.agent.meta_filter import Filters, MetaFilter
from app.analysis import calibration as cb
from app.analysis import conformal as cf
from app.analysis import odds
from app.analysis import session_clock as sc
from app.analysis import setup_history as sh
from app.analysis.walk import known_at
from app.api.agents import clock
from app.api.deps import get_bar_service, get_python_strategies, get_strategies
from app.api.odds_why import OddsExplain, explain
from app.api.setup_history import Drawn, DrawnPlanRequest, SetupSpec, drawn, strategy_entry
from app.api.strategies import bar_times
from app.backtest import evaluation as ev
from app.backtest.evaluation import reliability
from app.backtest.python_loader import PythonStrategies
from app.backtest.signals import bar_days
from app.data.bar_service import BarService
from app.data.trading_calendar import hours_of
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.catalog import CATALOG
from app.indicators.forecast_signal import refit_spans
from app.indicators.registry import bar_keys, load_peers
from app.indicators.residual_mr import MARKET, benchmark_of
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.settings import ProbabilitySettings, Quant, WhySettings
from app.storage.documents import DocumentStore

router = APIRouter(tags=["trade-plan"])

SourceId = Literal["forecast", "meta_label", "regime", "setup", "session", "residual"]
#: The sources and their raw columns, in this order.
SOURCES: tuple[tuple[SourceId, str, int], ...] = (
    ("forecast", "Forecast P(up) (F1)", 1),
    ("meta_label", "Meta-label (AG6)", 1),
    ("regime", "Regime (G1)", 2),
    ("setup", "Setup history (DT1)", 2),
    ("session", "Session clock (DT2)", 2),
    ("residual", "Residual s-score (QB1)", 1),
)
COLUMNS = tuple(
    np.arange(sum(n for *_, n in SOURCES[:k]), sum(n for *_, n in SOURCES[: k + 1]))
    for k in range(len(SOURCES))
)
#: The forecast indicator's longest horizon (``forecast``'s param).
FORECAST_MAX_H = 60
BINS = 10


def get_filters_or_none(request: Request) -> Filters | None:
    return getattr(request.app.state, "filters", None)


class OddsRequest(DrawnPlanRequest):
    setup: SetupSpec | None = Field(default=None, description="The History form's setup (DT1)")
    meta_model: str | None = Field(
        default=None, max_length=64, description="A saved model whose meta-label (AG6) is read"
    )
    settings: ProbabilitySettings = Field(default_factory=ProbabilitySettings)
    what_if: WhySettings = Field(
        default_factory=WhySettings, description="The why card's search (DT12)"
    )
    quant: Quant = Field(
        default_factory=Quant,
        description="The s-score's window and band (QB1); the sources' false discovery rate (QB3)",
    )


class OddsSource(BaseModel):
    id: SourceId
    name: str
    status: Literal["kept", "zero", "left_out"] = Field(
        description="Kept with its weights, weight 0 (adds nothing), or left out (why)"
    )
    why: str | None
    weights: list[float] = Field(description="Its slopes on standardised columns (kept only)")
    kept_share: float | None = Field(description="Share of the walk's fitted refits keeping it")
    brier: float | None = Field(description="Out of sample, alone and calibrated")
    brier_constant: float | None = Field(description="The constant's, on the same rows (DT17, D7)")
    skill: float | None = Field(description="1 - brier / brier_constant, on those rows")
    n: int = Field(description="Rows its Brier is on")
    p_value: float | None = Field(
        default=None,
        description="One-sided Diebold-Mariano p-value of beating the constant (QB3); null: "
        "cannot be computed",
    )
    q_value: float | None = Field(default=None, description="Its q-value among the sources (FDR)")
    survives: bool | None = Field(
        default=None, description="Beats the constant after the family's FDR; null: not tested"
    )


class OddsBin(BaseModel):
    forecast: float | None
    observed: float | None
    count: int


class OddsRange(BaseModel):
    centre: Literal["forecast", "zero"]
    method: Literal["split", "normalised"]
    coverage: float = Field(description="Stated")
    measured: float | None = Field(description="Out of sample (null: no range tested yet)")
    tested: int
    low_pct: float | None = Field(description="Now, the move's range in % (null: not enough)")
    high_pct: float | None
    low: float | None = Field(description="Now, as prices from the origin's close")
    high: float | None
    residuals: int = Field(description="Calibration residuals behind the range now")
    why: str | None


class OddsResponse(BaseModel):
    symbol: str
    interval: Interval
    side: Literal["long", "short"]
    h: int
    origin_time: str | int
    origin_close: float
    p: float | None = Field(description="Now: the calibrated P(target before stop)")
    p_raw: float | None = Field(description="Now: the stacked model's, before calibration")
    why: str | None = Field(description="No probability now: why")
    calibration: Literal["isotonic", "platt"] | None
    break_even: float = Field(
        description="1 / (1 + R): the hit rate that breaks even, before costs"
    )
    labelled: int = Field(description="Bars with a label (target or stop)")
    neither: int = Field(description="Bars that hit neither side by the horizon")
    events: int = Field(description="Now: the smaller class in the training rows")
    refits: int
    fitted: int = Field(description="Refits with a model")
    scored: int = Field(description="Rows with a calibrated out-of-sample probability")
    brier: float | None
    brier_constant: float | None = Field(description="The training base rate's, on the same rows")
    skill: float | None = Field(description="1 - brier / brier_constant")
    skill_low: float | None = Field(
        description="The skill's one-sided lower bound at Settings' confidence (Diebold-Mariano)"
    )
    origin_last_closed: bool = Field(
        description="The origin is the last closed bar now: the journal freezes p only then"
    )
    origin_closes_at: int = Field(description="When the origin bar closes (UTC s)")
    next_closes_at: int | None = Field(
        description="When the bar after the origin closes (UTC s); None: no bar after it yet. The "
        "origin is the last closed bar from origin_closes_at until this"
    )
    beats_constant: bool | None = Field(
        description="True: the lower bound is above 0; False: no better than the constant; "
        "None: cannot tell yet, or nothing scored (DT17, D12)"
    )
    sources: list[OddsSource]
    reliability: list[OddsBin]
    ranges: list[OddsRange]
    explain: OddsExplain | None = Field(
        description="The why card (DT12): the terms, the map, the threshold and what would "
        "change the decision; null with no probability now"
    )


def _num(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def with_fdr(sources: list[OddsSource], quant: Quant) -> list[OddsSource]:
    """The sources that have a p-value as one family (QB3): each one's q-value and whether it
    beats the constant at Settings > Quant's false discovery rate."""
    tested = [k for k, s in enumerate(sources) if s.p_value is not None]
    if not tested:
        return sources
    q = ev.fdr(np.array([sources[k].p_value for k in tested]), quant.fdr_method)
    out = list(sources)
    for k, value in zip(tested, q, strict=True):
        out[k] = out[k].model_copy(
            update={"q_value": float(value), "survives": bool(value <= quant.fdr_q)}
        )
    return out


def _meta_label(
    d: Drawn, interval: Interval, name: str | None, filters: Filters | None
) -> tuple[FloatArray, str | None]:
    """The model's walked P(earn) on this symbol and side: on a daily bar of its decision day, on
    a weekly or monthly bar the one holding that day (known by its close), on intraday bars the
    session after it (known by then); NaN elsewhere."""
    out = np.full(len(d.past), np.nan)
    if name is None:
        return out, "no saved model chosen"
    document = None if filters is None else filters.stored(name)
    if document is None:
        return out, "not computed yet: open the model's Meta-label filter card"
    f = MetaFilter.model_validate(document["filter"])
    sign = 1 if d.side == "long" else -1
    epoch = date(1970, 1, 1)
    trades = [
        ((t.day - epoch).days, t.p)
        for t in f.trades
        if t.symbol == d.info.symbol and t.side == sign and t.p is not None
    ]
    if not trades:
        return out, "the model has no walked trade on this symbol and side"
    days = bar_days(d.past, interval)
    unique = np.unique(days)
    for day, p in trades:
        if interval.is_intraday:
            nxt = int(np.searchsorted(unique, day, side="right"))
            if nxt == len(unique):
                continue
            out[days == int(unique[nxt])] = p
        elif interval is Interval.D1:
            out[days == day] = p
        else:  # the week or month bar starting on or before the day
            at = int(np.searchsorted(days, day, side="right")) - 1
            if at >= 0:
                out[at] = p
    return out, None


def _session(d: Drawn) -> tuple[FloatArray, FloatArray, str | None]:
    n = len(d.past)
    if d.past.session is None:
        return np.full(n, np.nan), np.full(n, np.nan), "intraday bars only"
    _, opens, closes = hours_of(d.info)
    day = sc.session_index(d.past.time, opens)
    ends = sc.bar_ends(d.past.time, sc.step_of(d.past.time), closes, day)
    frac = odds.session_fraction(d.past.time, ends, opens[day], closes[day])
    return frac, (frac - 0.5) ** 2, None


def features(
    d: Drawn, body: OddsRequest, filters: Filters | None
) -> tuple[FloatArray, FloatArray, dict[int, str]]:
    """Every bar's raw columns (``SOURCES``), F1's expected log move, and why a source is out."""
    n, h = len(d.past), body.h
    raw = np.full((n, sum(c for *_, c in SOURCES)), np.nan)
    why: dict[int, str] = {}
    expected = np.full(n, np.nan)
    if h <= FORECAST_MAX_H:
        f1 = CATALOG["forecast"].run(d.past, {"horizon": h})
        raw[:, 0] = cb.logit(f1["p_up"] / 100)
        expected = f1["expected"] / 100
    else:
        why[0] = f"the forecast's horizon is {fmt(FORECAST_MAX_H, 'count')} bars at most"
    raw[:, 1], missing = _meta_label(d, body.interval, body.meta_model, filters)
    if missing is not None:
        why[1] = missing
    raw[:, 1] = cb.logit(raw[:, 1])
    raw[:, 2] = CATALOG["variance_ratio"].run(d.past)["z"]
    raw[:, 3] = CATALOG["hv_percentile"].run(d.past)["rank"] / 100
    if d.fired is None:
        why[3] = "no setup in the History form"
    else:
        ok = sh.eligible(d.past, d.sigma, d.closes, d.last)
        bars = np.flatnonzero(d.fired & ok)
        played = sh.play(d.past, d.sigma, bars, d.kt, d.ks, h, d.side, sh.Costs(), d.last)
        played, _ = sh.counted(played)
        hit = (played.code == sh.TARGET) | (played.code == sh.STOP) | (played.code == sh.BOTH)
        played = played.take(hit)
        raw[:, 4] = d.fired.astype(np.float64)
        raw[:, 5] = odds.setup_rate(n, played.exit, (played.code == sh.TARGET).astype(np.float64))
    raw[:, 6], raw[:, 7], missing = _session(d)
    if missing is not None:
        why[4] = missing
    if d.residual is not None:
        raw[:, 8] = d.residual(d.past)
    elif benchmark_of(d.info) is None:
        why[5] = "a US stock with a sector ETF only"
    else:
        etf = benchmark_of(d.info)
        why[5] = f"the daily bars of {MARKET} or {etf} are not here"
    return raw, expected, why


def closed_days(days: IntArray, s: FloatArray, rows: IntArray, before: bool) -> FloatArray:
    """Each row's value of the last day whose key in ``days`` (ascending: day numbers, or weeks
    or months) is up to the row's (``before``: before it); ``s`` the days' values, NaN before
    the first."""
    i = np.searchsorted(days, rows, side="left" if before else "right") - 1
    out = np.full(len(rows), np.nan)
    out[i >= 0] = s[i[i >= 0]]
    return out


def with_residual(d: Drawn, body: OddsRequest, service: BarService) -> Drawn:
    """``d`` with its s-score against SPY and its sector ETF (``residual_mr``, the Quant
    settings' window and band, in days), when it has one and their bars are here. Always on
    daily bars (QB-D13, ADR 0142): a row of an intraday plan reads the last day closed before
    its session's."""
    etf = benchmark_of(d.info)
    if etf is None:
        return d
    spec, q = CATALOG["residual_mr"], body.quant
    params = {
        "benchmark": etf,
        "length": q.window,
        "min_half_life": q.min_half_life,
        "max_half_life": q.max_half_life,
    }

    def daily(symbol: str) -> BarFrame:
        return service.get_bars(
            symbol, Interval.D1, adjusted=body.adjusted, limit=1_000_000_000
        ).frame

    peers = load_peers(spec, params, daily)
    if peers is None or len(peers) < len(spec.peers(params)):
        return d
    try:
        days = daily(d.info.symbol)
    except ChartLabError:  # no daily bars of its own: the source is left out
        return d
    s = spec.run(days, params, peers=peers, interval=Interval.D1)["s"]
    # Intraday: the day closed before the bar's session; else the last day of its day, week or
    # month (a weekly bar's time is its first day).
    intraday = body.interval.is_intraday
    keys = days.time // SECONDS_PER_DAY if intraday else bar_keys(days.time, body.interval)

    def residual(past: BarFrame) -> FloatArray:
        rows = bar_days(past, body.interval) if intraday else bar_keys(past.time, body.interval)
        return closed_days(keys, s, rows, before=intraday)

    return replace(d, residual=residual)


def _ranges(
    d: Drawn, h: int, expected: FloatArray, firsts: np.ndarray, cfg: ProbabilitySettings
) -> list[OddsRange]:
    n, close = len(d.past), d.past.close
    y = np.full(n, np.nan)
    if h < n:  # else no move is known yet
        y[: n - h] = np.log(close[h:] / close[: n - h])
    known = known_at(np.arange(n) + h, h, np.arange(n))
    scale = np.where(d.sigma > 0, d.sigma, np.nan) * math.sqrt(h)
    have_f1 = bool(np.isfinite(expected).any())
    rows = np.isfinite(scale) & (np.isfinite(expected) if have_f1 else True)
    y = np.where(rows, y, np.nan)
    out: list[OddsRange] = []
    centres: list[tuple[Literal["forecast", "zero"], FloatArray]] = [("zero", np.zeros(n))]
    if have_f1:
        centres.insert(0, ("forecast", np.nan_to_num(expected, nan=0.0)))
    for name, centre in centres:
        for method in ("split", "normalised"):
            s = None if method == "split" else scale
            for coverage in (cfg.coverage_low, cfg.coverage_high):
                w = cf.walk(y, centre, s, known, firsts, coverage, cfg.min_residuals, odds.CAP)
                inside, tested = cf.covered(y, w.lo, w.hi)
                lo, hi, used = cf.now(
                    y, centre, s, known, n - 1, coverage, cfg.min_residuals, odds.CAP
                )
                # The coverage's rank needs n >= c / (1 - c) scores, beside the setting's least.
                need = max(cfg.min_residuals, math.ceil(coverage / (1 - coverage) - 1e-9))
                why = f"Not enough yet ({fmt(used, 'count')} of {fmt(need, 'count')} residuals)"
                if name == "forecast" and not math.isfinite(expected[-1]):
                    lo = hi = math.nan
                    why = "the forecast has no value at the origin"
                enough = math.isfinite(lo)
                out.append(
                    OddsRange(
                        centre=name,
                        method=method,
                        coverage=coverage,
                        measured=inside / tested if tested else None,
                        tested=tested,
                        low_pct=100 * math.expm1(lo) if enough else None,
                        high_pct=100 * math.expm1(hi) if enough else None,
                        low=float(close[-1] * math.exp(lo)) if enough else None,
                        high=float(close[-1] * math.exp(hi)) if enough else None,
                        residuals=used,
                        why=None if enough else why,
                    )
                )
    return out


@router.post("/odds", response_model=OddsResponse)
def post_odds(
    body: OddsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    saved: Annotated[DocumentStore, Depends(get_strategies)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    filters: Annotated[Filters | None, Depends(get_filters_or_none)],
    now_: Annotated[datetime, Depends(clock)],
) -> OddsResponse:
    """The drawing's calibrated odds and its move's ranges (module docstring)."""
    d = with_residual(drawn(body, body.setup, service, saved, files), body, service)
    cfg, h, n = body.settings, body.h, len(d.past)
    origin = n - 1
    raw, expected, why = features(d, body, filters)
    ok = sh.eligible(d.past, d.sigma, d.closes, d.last)
    played = sh.play(d.past, d.sigma, np.flatnonzero(ok), d.kt, d.ks, h, d.side, sh.Costs(), d.last)
    hit = (played.code == sh.TARGET) | (played.code == sh.STOP) | (played.code == sh.BOTH)
    labelled = played.take(hit)
    rows = odds.Rows(
        start=labelled.bar,
        known=known_at(labelled.exit, h, np.arange(n)),
        y=(labelled.code == sh.TARGET).astype(np.float64),
        raw=raw[labelled.bar],
    )
    period = "week" if body.interval.is_intraday else "month"
    firsts = np.array([s for s, _ in refit_spans(d.past, period)], dtype=np.int64)
    method, below, events = cfg.calibration, cfg.platt_below, cfg.min_events
    end = cfg.min_end_block
    walked = odds.walk(rows, COLUMNS, firsts, method, below, events, min_end=end)
    current = odds.now(
        rows, walked, COLUMNS, origin, raw[origin : origin + 1], method, below, events, min_end=end
    )

    scored = np.isfinite(walked.combined)
    y = rows.y[scored]
    b = cb.brier(walked.combined[scored], y)
    b0 = cb.brier(walked.constant[scored], y)
    low = cb.skill_lower_bound(
        walked.combined[scored], walked.constant[scored], y, h - 1, cfg.beats_confidence
    )
    fitted = [r for r in walked.refits if r.stack is not None]
    sources: list[OddsSource] = []
    weights = current.refit.stack.weights() if current.refit.stack is not None else []
    for k, (sid, name, _) in enumerate(SOURCES):
        alone = walked.alone[k]
        both = scored & np.isfinite(alone)
        ba, c0 = cb.brier(alone[both], rows.y[both]), cb.brier(walked.constant[both], rows.y[both])
        if k in current.refit.kept:
            status, reason = "kept", None
            w = [float(v) for v in weights[current.refit.kept.index(k)]]
        elif k in current.refit.usable:
            status, reason, w = "zero", "adds nothing: weight 0", []
        else:
            status, w = "left_out", []
            reason = why.get(k) or (
                current.refit.why or "known on under 30% of the training rows, or constant"
            )
        sources.append(
            OddsSource(
                id=sid,
                name=name,
                status=status,
                why=reason,
                weights=w,
                kept_share=sum(k in r.kept for r in fitted) / len(fitted) if fitted else None,
                brier=_num(ba),
                brier_constant=_num(c0),
                skill=_num(1 - ba / c0) if c0 > 0 else None,
                n=int(both.sum()),
                p_value=_num(
                    cb.skill_p_value(alone[both], walked.constant[both], rows.y[both], h - 1)
                ),
            )
        )
    sources = with_fdr(sources, body.quant)
    bins = reliability(walked.combined[scored], y, BINS) if scored.any() else None
    reward = abs(body.target - body.entry) / abs(body.entry - body.stop)
    enters = None
    if math.isfinite(current.p):
        origin_time = int(d.past.time[-1])
        enters = strategy_entry(body, body.setup, service, saved, files, origin_time)
    card = explain(d, h, raw[origin], current, 1 / (1 + reward), body.what_if, enters, body.setup)
    no_p = None
    if not math.isfinite(current.p):
        no_p = current.refit.why or "no calibration yet: too few out-of-sample predictions"
    shut, after = d.closes_at  # the journal's rule on the request's clock
    return OddsResponse(
        symbol=d.info.symbol,
        interval=body.interval,
        side=d.side,
        h=h,
        origin_time=bar_times(d.past.time[-1:], body.interval)[0],
        origin_close=float(d.past.close[-1]),
        origin_last_closed=shut <= now_.timestamp() < (after or math.inf),
        origin_closes_at=shut,
        next_closes_at=after,
        p=_num(current.p),
        p_raw=_num(current.raw),
        why=no_p,
        calibration=None if current.calibrator is None else current.calibrator.kind,
        break_even=1 / (1 + reward),
        labelled=len(rows.y),
        neither=int(np.count_nonzero(played.code == sh.NEITHER)),
        events=current.refit.events,
        refits=len(walked.refits),
        fitted=len(fitted),
        scored=int(scored.sum()),
        brier=_num(b),
        brier_constant=_num(b0),
        skill=_num(1 - b / b0) if b0 > 0 else None,
        skill_low=_num(low),
        beats_constant=None
        if not (math.isfinite(b) and math.isfinite(b0))
        else False
        if b >= b0
        else (True if low > 0 else None),
        sources=sources,
        reliability=[]
        if bins is None
        else [
            OddsBin(forecast=_num(f), observed=_num(o), count=c)
            for f, o, c in zip(bins.forecast, bins.observed, bins.count, strict=True)
        ],
        ranges=_ranges(d, h, expected, firsts, cfg),
        explain=card,
    )
