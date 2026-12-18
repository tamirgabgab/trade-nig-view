r"""One candidate of QB8's board (ADR 0155): DT11's calibrated odds of a plan at its last close,
with the cross-asset regime as four more candidate sources, and its expected R net of costs.

Run in the ranking's worker process (a Python loop), on frames read before it: nothing here reads
the cache. DT11's own ``/api/odds`` is not changed: its sources and their raw columns are read as
they are (``app.api.odds.features``), and the regime's columns are appended for this stack only.

**The plan.** Long, at the last close :math:`C`, the stop :math:`k_s \sigma \sqrt h` and the target
:math:`k_t \sigma \sqrt h` away in log terms (:math:`\sigma` DT1's volatility a day at the close,
:math:`k_s, k_t` Settings > Quant's ``plan_stop_sigma`` and ``plan_target_sigma``), held :math:`h`
days at most: every past bar of the stock is played the same way (``setup_history.play``).

**The regime sources** (QB4's ETFs): at each bar, the change of :math:`\ln(A/B)` over
``regime_days`` bars for TLT/IEF (the curve), HYG/LQD (credit), RSP/SPY (concentration), and of
:math:`\ln \text{UUP}` (the dollar) (``ranking.trend``). A regime source stays in the stack only
when it beats the constant out of sample, alone and calibrated, after the false discovery rate over
every source of the stack (as DT11's with_fdr, QB3); else its weight is 0 and it says why. Then the
walk runs again on DT11's sources and the regime sources kept.

**Chosen on one half, judged on the other** (QB-D26). The first walk's out-of-sample rows are split
in time at the bar :math:`b` where the later half starts: the sources are chosen on the rows whose
label is known before :math:`b` (purged, as the walk's training rows), and the stack's skill and
"beats the base rate" are judged on the rows from :math:`b` on only, which the choice never saw.

**The expected R.** Of the plan's past bars, a share :math:`s_n` hits neither side within
:math:`h` days (its mean R :math:`m_n`, at the horizon's close); DT11's probability :math:`p` is of
the target first among the others, whose mean R are :math:`w` (target) and :math:`\ell` (stop):

.. math:: E[R] = (1 - s_n)\,\bigl(p\,w + (1 - p)\,\ell\bigr) + s_n m_n - c_R, \qquad
          c_R = \frac{c}{1 - e^{-k_s \sigma \sqrt h}}

:math:`c` the round trip's cost as a share of the price, :math:`c_R` the same in R. Its interval
reads :math:`p` at the ends of the 95% Wilson interval of the out-of-sample rows in :math:`p`'s
reliability bin (a tenth wide).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal, cast

import numpy as np
import numpy.typing as npt

from app.analysis import calibration as cb
from app.analysis import odds
from app.analysis import ranking as rk
from app.analysis import setup_history as sh
from app.analysis.beta import align
from app.analysis.volatility import unit_volatility, wilson
from app.analysis.walk import known_at
from app.api.odds import COLUMNS, SOURCES, OddsRequest, features, with_residual
from app.api.setup_history import drawn
from app.backtest.evaluation import fdr
from app.errors import DataUnavailableError
from app.indicators.forecast_signal import refit_spans
from app.models.bars import BarFrame, FloatArray, IntArray, Interval
from app.models.settings import ProbabilitySettings, Quant
from app.models.symbols import SymbolInfo

if TYPE_CHECKING:
    from app.backtest.python_loader import PythonStrategies
    from app.data.bar_service import BarService
    from app.storage.documents import DocumentStore

#: The regime sources: (id, name, numerator, denominator or None).
REGIME: tuple[tuple[str, str, str, str | None], ...] = (
    ("curve", "Curve: TLT/IEF trend", "TLT", "IEF"),
    ("credit", "Credit: HYG/LQD trend", "HYG", "LQD"),
    ("dollar", "Dollar: UUP trend", "UUP", None),
    ("breadth", "Concentration: RSP/SPY trend", "RSP", "SPY"),
)
REGIME_SYMBOLS = tuple(sorted({s for _, _, a, b in REGIME for s in (a, b) if s is not None}))
#: The calibration bins the current probability's interval counts in (Settings > Quant's
#: ``board_bins``, DEF13).
BINS = 10
Z95 = 1.959963984540054

Status = Literal["kept", "zero", "left_out"]


@dataclass(frozen=True, slots=True)
class SourceOut:
    id: str
    name: str
    status: Status
    why: str | None
    regime: bool
    skill: float | None
    q: float | None


@dataclass(frozen=True, slots=True)
class Odds:
    """A candidate's odds and expected R (NaN: none, ``why`` says why)."""

    entry: float
    stop: float
    target: float
    sigma: float
    p: float = math.nan
    p_low: float = math.nan
    p_high: float = math.nan
    e_r: float = math.nan
    e_r_low: float = math.nan
    e_r_high: float = math.nan
    cost_r: float = math.nan
    neither: float = math.nan
    labelled: int = 0  # the plays the verdict is judged on (QB-D26)
    skill: float = math.nan
    beats_constant: bool | None = None
    why: str | None = None
    sources: list[SourceOut] = field(default_factory=list[SourceOut])


class _Bars:
    """What ``drawn`` and ``with_residual`` read of a ``BarService``: the frames read before."""

    def __init__(self, frames: dict[str, BarFrame], info: SymbolInfo) -> None:
        self._frames, self._info = frames, info

    def get_bars(self, symbol: str, interval: Interval, **_: object) -> SimpleNamespace:
        del interval
        if symbol not in self._frames:  # as the cache says it: the s-score is then left out
            raise DataUnavailableError(f"No daily bars of {symbol}")
        return SimpleNamespace(frame=self._frames[symbol], symbol=self._info)


def regime_columns(past: BarFrame, frames: dict[str, BarFrame], days: int) -> FloatArray:
    """The four regime sources' raw columns on ``past``'s bars (NaN where an ETF is missing)."""
    out = np.full((len(past), len(REGIME)), np.nan)
    for k, (_, _, a, b) in enumerate(REGIME):
        if a not in frames or (b is not None and b not in frames):
            continue
        fa = align(past.time, frames[a].time, frames[a].close)
        fb = None if b is None else align(past.time, frames[b].time, frames[b].close)
        out[:, k] = rk.trend(fa, fb, days)
    return out


def _num(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def candidate(  # noqa: PLR0915 - one candidate's steps, in their order
    info: SymbolInfo,
    frames: dict[str, BarFrame],
    h: int,
    quant: Quant,
    prob: ProbabilitySettings,
    cost: float,
) -> Odds:
    """The candidate's plan, odds and expected R (module docstring). ``frames``: the stock's
    adjusted daily bars under its symbol, SPY's and its sector ETF's, and the regime ETFs'."""
    frame = frames[info.symbol]
    sigma = unit_volatility(frame)
    s0, close = float(sigma[-1]), float(frame.close[-1])
    root = math.sqrt(h)
    if not (math.isfinite(s0) and s0 > 0):
        return Odds(close, math.nan, math.nan, s0, why="no volatility at the close yet")
    stop = close * math.exp(-quant.plan_stop_sigma * s0 * root)
    target = close * math.exp(quant.plan_target_sigma * s0 * root)
    body = OddsRequest(
        symbol=info.symbol,
        time=int(frame.time[-1]),
        entry=close,
        target=target,
        stop=stop,
        h=h,
        settings=prob,
        quant=quant,
    )
    bars = cast("BarService", _Bars(frames, info))
    nothing = cast("DocumentStore", None)
    d = with_residual(drawn(body, None, bars, nothing, cast("PythonStrategies", None)), body, bars)
    n = len(d.past)
    raw6, _, why6 = features(d, body, None)
    raw = np.column_stack([raw6, regime_columns(d.past, frames, quant.regime_days)])
    base = raw6.shape[1]
    columns_all = (*COLUMNS, *(np.array([base + k]) for k in range(len(REGIME))))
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
    firsts = np.array([s for s, _ in refit_spans(d.past, "month")], dtype=np.int64)
    method, below, events, end = (
        prob.calibration,
        prob.platt_below,
        prob.min_events,
        prob.min_end_block,
    )

    def walked(columns: tuple[np.ndarray, ...]) -> odds.Walked:
        return odds.walk(rows, columns, firsts, method, below, events, min_end=end)

    first = walked(columns_all)
    split = later_half(rows.start, np.isfinite(first.combined))
    choose = np.isfinite(first.combined) & (rows.known < split)
    pvals: list[float] = []
    skills: list[float] = []
    for k in range(len(columns_all)):
        both = choose & np.isfinite(first.alone[k])
        a, c, y = first.alone[k][both], first.constant[both], rows.y[both]
        b, b0 = cb.brier(a, y), cb.brier(c, y)
        skills.append(1 - b / b0 if b0 > 0 else math.nan)
        pvals.append(cb.skill_p_value(a, c, y, h - 1))
    tested = [k for k, v in enumerate(pvals) if math.isfinite(v)]
    q = np.full(len(columns_all), np.nan)
    if tested:
        q[tested] = fdr(np.array([pvals[k] for k in tested]), quant.fdr_method)
    kept_regime = [k for k in range(len(REGIME)) if q[base_k(k)] <= quant.fdr_q]
    columns = (*COLUMNS, *(columns_all[base_k(k)] for k in kept_regime))
    walk = first if len(kept_regime) == len(REGIME) else walked(columns)
    origin = n - 1
    now = odds.now(
        rows, walk, columns, origin, raw[origin : origin + 1], method, below, events, min_end=end
    )
    sources = _sources(now, kept_regime, why6, skills, q)
    scored = np.isfinite(walk.combined)
    judged = scored & (rows.start >= split)
    y = rows.y[judged]
    b, b0 = cb.brier(walk.combined[judged], y), cb.brier(walk.constant[judged], y)
    low = cb.skill_lower_bound(
        walk.combined[judged], walk.constant[judged], y, h - 1, prob.beats_confidence
    )
    beats = None
    if math.isfinite(b) and math.isfinite(b0):
        beats = False if b >= b0 else (True if low > 0 else None)
    complete = played.code != sh.OPEN
    neither = played.code[complete] == sh.NEITHER
    s_n = float(neither.mean()) if complete.any() else math.nan
    m_n = float(played.r_gross[complete][neither].mean()) if neither.any() else 0.0
    win = _mean(labelled.r_gross[labelled.code == sh.TARGET])
    loss = _mean(labelled.r_gross[labelled.code != sh.TARGET])
    cost_r = cost / (1 - math.exp(-quant.plan_stop_sigma * s0 * root))
    out = Odds(
        close, stop, target, s0, cost_r=cost_r, neither=s_n, labelled=int(judged.sum()),
        skill=1 - b / b0 if b0 > 0 else math.nan, beats_constant=beats, sources=sources,
    )  # fmt: skip
    if not math.isfinite(now.p):
        why = now.refit.why or "no calibration yet: too few out-of-sample predictions"
        return replace(out, why=why)
    bins = quant.board_bins
    bin_of = np.minimum(np.floor(walk.combined[scored] * bins), bins - 1)
    n_bin = int((bin_of == min(math.floor(now.p * bins), bins - 1)).sum())
    lo, hi = wilson(now.p * n_bin, n_bin, Z95)

    def e_r(p: float) -> float:
        return (1 - s_n) * (p * win + (1 - p) * loss) + s_n * m_n - cost_r

    return replace(
        out, p=now.p, p_low=lo, p_high=hi, e_r=e_r(now.p), e_r_low=e_r(lo), e_r_high=e_r(hi)
    )


def later_half(start: IntArray, scored: npt.NDArray[np.bool_]) -> int:
    """The bar where the later half of the scored rows starts (QB-D26); past every bar if none."""
    at = np.flatnonzero(scored)
    return int(start[at[len(at) // 2]]) if len(at) else np.iinfo(np.int64).max


def base_k(k: int) -> int:
    """The index of regime source ``k`` among the stack's sources."""
    return len(SOURCES) + k


def _mean(x: FloatArray) -> float:
    return float(x.mean()) if len(x) else math.nan


def _sources(
    now: odds.Now,
    kept_regime: list[int],
    why6: dict[int, str],
    skills: list[float],
    q: FloatArray,
) -> list[SourceOut]:
    """Each source's status in the final stack: DT11's six as DT11 says them, then the regime's."""
    out: list[SourceOut] = []
    names = [(sid, name, False) for sid, name, _ in SOURCES] + [
        (rid, name, True) for rid, name, _, _ in REGIME
    ]
    # In the final stack, regime source k (kept) sits at index len(SOURCES) + kept_regime.index(k).
    for k, (sid, name, regime) in enumerate(names):
        at = k
        if regime:
            r = k - len(SOURCES)
            if r not in kept_regime:
                why = (
                    "does not beat the constant out of sample after the false discovery rate"
                    if math.isfinite(q[k])
                    else "cannot be tested: no bars of its ETFs, or too few rows with its value"
                )
                out.append(SourceOut(sid, name, "zero", why, True, _num(skills[k]), _num(q[k])))
                continue
            at = len(SOURCES) + kept_regime.index(r)
        if at in now.refit.kept:
            status, why = "kept", None
        elif at in now.refit.usable:
            status, why = "zero", "adds nothing: weight 0"
        else:
            status = "left_out"
            why = why6.get(at) or now.refit.why or "known on under 30% of the training rows"
        out.append(SourceOut(sid, name, status, why, regime, _num(skills[k]), _num(q[k])))
    return out
