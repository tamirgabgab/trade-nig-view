r"""Honest evaluation of a forward record (AG5, ADR 0095): a live account's or a forward paper
agent's, against what its models' evidence expected. Nothing here writes, and no number of the
engine, the agent or a model moves: it reads the agent's run as its last run showed it.

**The forward record** is the account's equity in dollars (the trading: the dollar's move is the
account's, not the model's) at the close of each NYSE session from its start, final only (16
minutes after the close, ``FINAL_S``), and its daily returns :math:`r_1 \dots r_T` from the
dollars it started with; buy-and-hold's the same on its curve. An agent started on bars its
strategies were made on (a forward agent may start in the past) is out of sample only after the
latest day of their data (``forward_from``): its record starts at the first session after it, from
the equity at the close before, and so does the band (drawn on the curve itself before it); each
sleeve's trades and forecasts count after its own strategy's day (the journal's ``in_sample``).

**The expectation band** is ``evaluation.band`` on its models' records (``record``) at the
account's weights (equal: each model by its symbols' share; fixed: its weight; risk parity: as
equal, the weights it would take are not known ahead), the growth of 1 after each session drawn
times the dollars at the start (and each point's rate in a shekel account). The record is
**below** the band when its last final session is under the simultaneous lower band of a
record of its length, **above** when over the 95% point, else **inside** (answers 79, 84); none of
them before 60 sessions (BT4): a shorter record tells a lost edge from bad luck no better than a
coin, and a healthy account would be called below three times as often (ADR 0265).

**The statistics**, each with the observations it needs (answer 83), else "not enough yet":

* the forward Deflated Sharpe with one trial, :math:`\mathrm{PSR}(0)` on :math:`r` (60 returns),
  and on the excess over buy-and-hold, :math:`r - r^{bh}`;
* "about :math:`N` more months": the MinTRL of the models' out-of-sample Sharpe against 0 (in
  sessions, 21 a month) less :math:`T`; the record's own MinTRL from 60 returns;
* the rolling Sharpe of 63 sessions, :math:`\sqrt{252}\,\bar r / s` (answer 88), against the
  out-of-sample one;
* the closed trades' hit rate and average win and loss (20 trades);
* the calibration of the forecast's P(up) at each decision bar of the sleeves' symbols, against
  whether the close :math:`h` bars on was higher (answer 85): from the start (forward) and before
  it (history), each from 100 independent outcomes, :math:`\sum_s \lfloor n_s / h \rfloor`;
* the practice sessions (B6) on its symbols at its profile's interval (answer 87): how many beat
  buy-and-hold and the strategy, the median excess of the annual return, a sign test (5 sessions);
* against another forward record over the sessions both have (answer 86): each one's return and
  Sharpe, and :math:`\mathrm{PSR}(0)` of the difference of their returns (60 sessions).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.agent.accounts import FINAL_S
from app.agent.definition import AgentDefinition
from app.agent.record import RecordState
from app.agent.runner import AgentRun, cursor_of
from app.backtest import evaluation as stats
from app.backtest.families import FORECAST
from app.backtest.holdout import annual_return
from app.backtest.metrics import Metrics, above
from app.backtest.profiles import PROFILES
from app.backtest.rolling import SESSIONS, rolling_sharpe
from app.data.trading_calendar import nyse_hours
from app.models.bars import FloatArray, IntArray

MIN_RETURNS = 60
MIN_TRADES = 20
MIN_OUTCOMES = 100
MIN_BIN = 10
MIN_SESSIONS = 5
ROLLING = 63
MONTH = 21  # sessions
USUAL_S = 390 * 60  # a session's length but a half day's, 09:30 to 16:00


class Enough(BaseModel):
    """What a statistic has and needs; ``ok``: it is shown."""

    have: int
    need: int
    ok: bool


def enough(have: int, need: int) -> Enough:
    return Enough(have=have, need=need, ok=have >= need)


class BandOut(BaseModel):
    status: Literal["ready", "computing", "failed", "none"]
    note: str | None = Field(default=None, description="Why there is none, or why not exact")
    exact: bool = False
    returns: int = Field(default=0, description="The daily returns it is drawn from")
    p5: list[float] = Field(
        default_factory=list[float], description="At each point of the curve, in its money"
    )
    p50: list[float] = Field(default_factory=list[float])
    p95: list[float] = Field(default_factory=list[float])
    lower: list[float] = Field(
        default_factory=list[float], description="The simultaneous lower band: 95% never cross it"
    )
    state: Literal["inside", "below", "above"] | None = Field(
        default=None,
        description="Its last final session against the band; null: under 60 sessions",
    )


class SharpeOut(BaseModel):
    enough: Enough
    annual: float | None = Field(description="sqrt(252) x the mean / the deviation of the returns")
    psr: float | None = Field(description="PSR(0) with one trial: the forward Deflated Sharpe")


class TrackOut(BaseModel):
    out_of_sample: float | None = Field(description="The models' annual Sharpe, OOS and holdout")
    needed: float | None = Field(
        description="Sessions its out-of-sample Sharpe needs (MinTRL at 95%); null: none is "
        "long enough"
    )
    months_left: float | None = Field(description="(needed - T) / 21, at least 0")
    own: float | None = Field(description="The record's own MinTRL (from 60 returns)")


class TradesOut(BaseModel):
    enough: Enough
    hit_rate: float | None
    average_win: float | None = Field(description="% a trade")
    average_loss: float | None


class CalibrationOut(BaseModel):
    enough: Enough = Field(description="Independent outcomes: horizons that do not overlap")
    n: int
    forecast: list[float | None]
    observed: list[float | None]
    count: list[int]
    brier: float | None
    brier_base: float | None


class PracticeOut(BaseModel):
    enough: Enough
    beat_hold: int
    beat_strategy: int
    median_excess: float | None = Field(description="Your annual return less buy-and-hold's, %")
    p_value: float | None = Field(description="Sign test of beating buy-and-hold")
    forward_excess: float | None = Field(
        description="The record's annual return less buy-and-hold's, % (from 60 returns)"
    )


class CompareOut(BaseModel):
    id: str
    name: str
    note: str | None = Field(default=None, description="Why it could not be compared")
    enough: Enough = Field(description="The sessions both have")
    mine: float | None = Field(description="Total return over them, %")
    theirs: float | None
    mine_sharpe: float | None
    theirs_sharpe: float | None
    psr: float | None = Field(description="PSR(0) of my returns less theirs")


class Candidate(BaseModel):
    id: str
    name: str


class SymbolForward(BaseModel):
    strategy: str
    symbol: str
    trades: int
    hits: int
    net: float = Field(description="% compounded over its closed trades")


class EvaluationOut(BaseModel):
    currency: Literal["ILS", "USD"]
    sessions: int = Field(description="T: its final sessions' returns")
    band: BandOut
    forward: SharpeOut
    excess: SharpeOut = Field(description="On its returns less buy-and-hold's")
    track: TrackOut
    rolling: list[float] = Field(description="At each session close from the 63rd")
    trades: TradesOut
    calibration: CalibrationOut
    history: CalibrationOut = Field(description="The same before its start")
    practice: PracticeOut
    candidates: list[Candidate] = Field(description="Records it can be compared with")
    compare: CompareOut | None
    by_symbol: list[SymbolForward]


# --- The record -----------------------------------------------------------------------------------


def session_at(times: IntArray) -> IntArray:
    """The NYSE session each point belongs to: the first that ends at it or later. A half day ends
    at the usual hour here, where its daily bar's point is (``close_times``)."""
    _, opens, closes = nyse_hours()
    return np.searchsorted(np.maximum(closes, opens + USUAL_S), times, side="left")


def sessions(times: IntArray, equity: FloatArray, upto: int) -> tuple[IntArray, FloatArray]:
    """(close, equity) at the last point of each NYSE session that closed by ``upto``."""
    closes = nyse_hours()[2]
    at = session_at(times)
    ok = times <= upto
    at, equity_ok = at[ok], equity[ok]
    if len(at) == 0:
        return np.array([], dtype=np.int64), np.array([])
    last = np.flatnonzero(np.append(np.diff(at) != 0, True))
    done = closes[np.minimum(at[last], len(closes) - 1)] <= upto
    return closes[at[last][done]], equity_ok[last][done]


def forward_from(ran: AgentRun) -> int:
    """The forward record's cut (UTC s): the midnight after the latest day its strategies' data
    reach; a bar closed by it is in-sample (the journal's ``in_sample``)."""
    return cursor_of(ran.data_until)


def record(ran: AgentRun, values: FloatArray, upto: int) -> tuple[IntArray, FloatArray, float]:
    """(close, value) of each final session of ``values`` (on the account's grid) after the cut
    (``forward_from``), and the value it starts from: the capital, or the last in-sample one."""
    closes, at = sessions(ran.account.times.astype(np.int64), values, upto)
    k = int(np.searchsorted(closes, forward_from(ran), side="right"))
    return closes[k:], at[k:], ran.capital if k == 0 else float(at[k - 1])


def annual(growth: float, years: float) -> float:
    """growth^(1/years) - 1; a growth at or under zero (a short's loss past the capital) is -1."""
    return max(0.0, growth) ** (1 / years) - 1


def returns_of(values: FloatArray, first: float) -> FloatArray:
    return values / np.concatenate(([first], values[:-1])) - 1


def sharpe_out(r: FloatArray) -> SharpeOut:
    e = enough(len(r), MIN_RETURNS)
    if not e.ok:
        return SharpeOut(enough=e, annual=None, psr=None)
    m = stats.moments(r)
    p = stats.psr(m, 0.0)
    return SharpeOut(
        enough=e, annual=m.sharpe * math.sqrt(SESSIONS), psr=None if math.isnan(p) else p
    )


def rolling(r: FloatArray, window: int = ROLLING) -> FloatArray:
    """The annual Sharpe of each ``window`` returns ending at each one from the ``window``-th
    (``rolling.rolling_sharpe``: the sample deviation, no risk-free rate, 0 without spread)."""
    return rolling_sharpe(r, window)


def excess_of(ran: AgentRun, r: FloatArray, upto: int) -> FloatArray:
    """``record``'s returns ``r`` above what the account's idle cash earned (BT1): the Sharpes'."""
    if ran.account.idle is None:
        return r
    _, grown, base = record(ran, ran.account.idle * ran.capital, upto)
    return above(r, returns_of(grown, base))


def combined_days(
    states: Sequence[tuple[RecordState, float]], *, excess: bool = False
) -> tuple[list[int], FloatArray]:
    """The ready records at their weights: each day that has a return, and the weighted mean of
    the returns that day (module docstring); ``excess``: above the interest on idle cash."""
    by_day: dict[int, list[tuple[float, float]]] = {}
    for s, w in states:
        assert s.record is not None  # noqa: S101 - ready
        values = s.record.excess() if excess else s.record.returns
        for d, r in zip(s.record.days, values, strict=True):
            by_day.setdefault(d, []).append((r, w))
    days = sorted(by_day)
    out = [sum(r * w for r, w in by_day[d]) / sum(w for _, w in by_day[d]) for d in days]
    return days, np.asarray(out, dtype=np.float64)


def combined_record(states: Sequence[tuple[RecordState, float]]) -> FloatArray | BandOut:
    """The models' records at their weights (module docstring); a BandOut when one is missing."""
    for s, _ in states:
        if s.status != "ready":
            return BandOut(status=s.status, note=s.note)
    return combined_days(states)[1]


def model_weights(definition: AgentDefinition) -> dict[str, float]:
    """Each model's weight in the account's record: its fixed weight, else its share of the
    symbols (risk parity and the others banded as equal, module docstring); a trend portfolio's:
    its row's record."""
    if definition.trend is not None:
        return {definition.trend.record: 100.0}
    weights: dict[str, float] = {}
    total = sum(len(s.symbols) for s in definition.strategies)
    for s in definition.strategies:
        fixed = definition.weighting == "fixed"
        w = s.weight if fixed and s.weight else 100 * len(s.symbols) / total
        weights[s.strategy] = weights.get(s.strategy, 0.0) + w
    return weights


def band_out(
    source: FloatArray,
    exact: bool,
    t: int,
    point: IntArray,
    scale: FloatArray,
    last_growth: float | None,
    own: FloatArray,
) -> BandOut:
    """The band at each curve point (its session ``point``: 0 the start's), times ``scale``; a
    point before the record's start (in-sample) is the curve's ``own``."""
    b = stats.band(source, max(t, 1))  # a later point (a session not final): the last step
    note = None if exact else "Walked on its profile's default choices: close to its record"
    if b is None:
        return BandOut(status="none", note="Fewer than two returns in its record")

    def at(q: FloatArray) -> list[float]:
        growth = np.concatenate(([1.0], q))[np.clip(point, 0, len(q))]
        return np.where(point > 0, growth * scale, own).tolist()

    state = None
    if last_growth is not None and t >= MIN_RETURNS:
        low, high = b.lower[t - 1], b.p95[t - 1]
        state = "below" if last_growth < low else "above" if last_growth > high else "inside"
    return BandOut(
        status="ready",
        note=note,
        exact=exact,
        returns=len(source),
        p5=at(b.p5),
        p50=at(b.p50),
        p95=at(b.p95),
        lower=at(b.lower),
        state=state,
    )


# --- Trades, calibration, practice ------------------------------------------------------------


def trades_out(rets: Sequence[float]) -> TradesOut:
    e = enough(len(rets), MIN_TRADES)
    if not e.ok:
        return TradesOut(enough=e, hit_rate=None, average_win=None, average_loss=None)
    wins = [x for x in rets if x > 0]
    losses = [x for x in rets if x <= 0]
    return TradesOut(
        enough=e,
        hit_rate=len(wins) / len(rets),
        average_win=100 * statistics.fmean(wins) if wins else None,
        average_loss=100 * statistics.fmean(losses) if losses else None,
    )


def outcomes(p_up: FloatArray, close: FloatArray, h: int) -> tuple[FloatArray, FloatArray]:
    """(P(up) in [0, 1], whether the close ``h`` bars on was higher) where both are known."""
    n = len(close)
    if n <= h:
        return np.array([]), np.array([])
    f, now, later = p_up[: n - h] / 100, close[: n - h], close[h:]
    ok = np.isfinite(f)
    return f[ok], (later[ok] > now[ok]).astype(np.float64)


def calibration_out(parts: Sequence[tuple[FloatArray, FloatArray, int]]) -> CalibrationOut:
    """The pooled reliability of ``parts`` (forecasts, outcomes, horizon)."""
    independent = sum(len(f) // h for f, _, h in parts)
    e = enough(independent, MIN_OUTCOMES)
    f = np.concatenate([p[0] for p in parts]) if parts else np.array([])
    o = np.concatenate([p[1] for p in parts]) if parts else np.array([])
    if not e.ok or len(f) == 0:
        return CalibrationOut(
            enough=e, n=len(f), forecast=[], observed=[], count=[], brier=None, brier_base=None
        )
    r = stats.reliability(f, o)

    def shown(values: tuple[float, ...]) -> list[float | None]:
        return [v if c >= MIN_BIN else None for v, c in zip(values, r.count, strict=True)]

    return CalibrationOut(
        enough=e,
        n=r.n,
        forecast=shown(r.forecast),
        observed=shown(r.observed),
        count=list(r.count),
        brier=r.brier,
        brier_base=r.brier_base,
    )


def practice_out(
    kept: Sequence[tuple[Metrics, Metrics, Metrics]], forward_excess: float | None
) -> PracticeOut:
    """``kept``: each session's (you, the strategy, buy-and-hold)."""
    e = enough(len(kept), MIN_SESSIONS)
    beat_hold = sum(annual_return(y) > annual_return(h) for y, _, h in kept)
    lost_hold = sum(annual_return(y) < annual_return(h) for y, _, h in kept)  # ties: neither
    beat_strategy = sum(annual_return(y) > annual_return(s) for y, s, _ in kept)
    excess = [annual_return(y) - annual_return(h) for y, _, h in kept]
    finite = [x for x in excess if math.isfinite(x)]
    return PracticeOut(
        enough=e,
        beat_hold=beat_hold,
        beat_strategy=beat_strategy,
        median_excess=100 * statistics.median(finite) if e.ok and finite else None,
        p_value=stats.sign_test(beat_hold, beat_hold + lost_hold) if e.ok else None,
        forward_excess=forward_excess,
    )


# --- The whole --------------------------------------------------------------------------------


def band_of(
    definition: AgentDefinition,
    ran: AgentRun,
    now: datetime,
    records: Callable[[str], RecordState],
    rates: FloatArray | None,
) -> tuple[BandOut, FloatArray | None]:
    """``ran``'s band (module docstring) and the models' returns above the interest, which their
    Sharpe reads (None: not ready); ``rates`` as ``evaluate``'s."""
    times = ran.account.times.astype(np.int64)
    _, equity, base = record(ran, ran.account.equity, int(now.timestamp()) - FINAL_S)
    t = len(equity)
    states = [(records(name), w) for name, w in model_weights(definition).items()]
    source = combined_record(states)
    if isinstance(source, BandOut):
        return source, None
    closes = nyse_hours()[2]
    after = int(np.searchsorted(closes, forward_from(ran), side="right"))
    own_session = session_at(times)
    first = max(int(own_session[0]), after) if len(times) else 0
    point = own_session - first + 1
    money = rates if rates is not None else np.ones(len(times))
    exact = all(s.record is not None and s.record.exact for s, _ in states)
    last = float(equity[-1] / base) if t else None
    own = ran.account.equity * money
    above_cash = combined_days(states, excess=True)[1]
    return band_out(source, exact, t, point, base * money, last, own), above_cash


def evaluate(
    definition: AgentDefinition,
    ran: AgentRun,
    now: datetime,
    records: Callable[[str], RecordState],
    rates: FloatArray | None,
    practice: Sequence[tuple[str, str, Metrics, Metrics, Metrics]],
    candidates: list[Candidate],
    compare: tuple[Candidate, AgentRun | str] | None,
) -> EvaluationOut:
    """``ran``'s evaluation (module docstring); ``rates``: the shekels a dollar at each point of
    its curve (a live account's), None: dollars; ``practice``: each kept session's (symbol,
    interval, you, the strategy, buy-and-hold); ``compare``: another record's run, or why it
    has none."""
    upto = int(now.timestamp()) - FINAL_S
    closes, equity, base = record(ran, ran.account.equity, upto)
    _, held, held_base = record(ran, ran.held, upto)
    r = returns_of(equity, base)
    r_bh = returns_of(held, held_base)
    x = excess_of(ran, r, upto)
    t = len(r)

    band, source = band_of(definition, ran, now, records, rates)

    # The track record against the models' out-of-sample one.
    track = TrackOut(out_of_sample=None, needed=None, months_left=None, own=None)
    if source is not None and len(source) > 1:
        m = stats.moments(source)
        needed = stats.min_track_record(m, 0.0)
        finite = math.isfinite(needed)
        own = stats.min_track_record(stats.moments(x), 0.0) if t >= MIN_RETURNS else math.inf
        track = TrackOut(
            out_of_sample=m.sharpe * math.sqrt(SESSIONS),
            needed=needed if finite else None,
            months_left=max(0.0, needed - t) / MONTH if finite else None,
            own=own if math.isfinite(own) else None,
        )
    roll = rolling(x)

    forward_parts, history_parts = _calibrations(ran)

    closed = [tr for tr in _trades(ran) if not tr[3]]
    by: dict[tuple[str, str], list[float]] = {}
    for strategy, symbol, ret, _ in closed:
        by.setdefault((strategy, symbol), []).append(ret)

    profile = PROFILES[definition.profile]
    interval = profile.decision_intervals[0]
    symbols = {x.upper() for x in definition.symbols}
    kept = [(y, s, h) for sym, iv, y, s, h in practice if sym.upper() in symbols and iv == interval]
    forward_excess = None
    if t >= MIN_RETURNS:
        years = t / SESSIONS
        forward_excess = 100 * (
            annual(float(equity[-1] / base), years) - annual(float(held[-1] / held_base), years)
        )

    return EvaluationOut(
        currency="USD" if rates is None else "ILS",
        sessions=t,
        band=band,
        forward=sharpe_out(x),
        excess=sharpe_out(r - r_bh),
        track=track,
        rolling=roll.tolist(),
        trades=trades_out([ret for _, _, ret, _ in closed]),
        calibration=calibration_out(forward_parts),
        history=calibration_out(history_parts),
        practice=practice_out(kept, forward_excess),
        candidates=candidates,
        compare=None if compare is None else compare_out(closes, r, x, compare, upto),
        by_symbol=[
            SymbolForward(
                strategy=s[0],
                symbol=s[1],
                trades=len(x),
                hits=sum(v > 0 for v in x),
                net=100 * (float(np.prod(1 + np.asarray(x))) - 1),
            )
            for s, x in sorted(by.items())
        ],
    )


def _calibrations(
    ran: AgentRun,
) -> tuple[list[tuple[FloatArray, FloatArray, int]], list[tuple[FloatArray, FloatArray, int]]]:
    """Each sleeve's forecast at its own profile's horizon, after its strategy's data and
    before."""
    forward: list[tuple[FloatArray, FloatArray, int]] = []
    history: list[tuple[FloatArray, FloatArray, int]] = []
    for sleeve in ran.sleeves:
        after = cursor_of(sleeve.frozen.data_until)
        params = FORECAST[sleeve.frozen.strategy.profile]
        h = int(params["horizon"])
        try:
            p_up = np.asarray(sleeve.indicators("forecast", None, params)["p_up"], dtype=np.float64)
        except ValueError:
            continue
        close = sleeve.frame.close
        cut = max(sleeve.start, int(np.searchsorted(sleeve.closes, after, side="right")))
        forward.append((*outcomes(p_up[cut:], close[cut:], h), h))
        history.append((*outcomes(p_up[:cut], close[:cut], h), h))
    return forward, history


def _trades(ran: AgentRun) -> list[tuple[str, str, float, bool]]:
    """(strategy, symbol, net return, still open) of each sleeve's trade the account took, entered
    after its strategy's data."""
    out: list[tuple[str, str, float, bool]] = []
    for i, sleeve in enumerate(ran.sleeves):
        after = cursor_of(sleeve.frozen.data_until)
        result = sleeve.traded.result
        scale, start = ran.account.scale[i], sleeve.start
        for k, trade in enumerate(result.trades):
            a, b = trade.entry_index - start, trade.exit_index - start + 1
            if not scale[max(a, 0) : max(b, a + 1)].max(initial=0) > 0:
                continue  # an episode the account could not take
            if int(sleeve.closes[trade.entry_index]) <= after:
                continue  # in-sample
            still = result.open_at_end and k == len(result.trades) - 1
            out.append((sleeve.frozen.name, sleeve.info.symbol, trade.ret, still))
    return out


def compare_out(
    closes: IntArray,
    r: FloatArray,
    x: FloatArray,
    other: tuple[Candidate, AgentRun | str],
    upto: int,
) -> CompareOut:
    """The record's returns ``r`` (``x``: above its interest) beside ``other``'s."""
    who, ran = other
    if isinstance(ran, str):
        nothing = dict.fromkeys(("mine", "theirs", "mine_sharpe", "theirs_sharpe", "psr"))
        return CompareOut(
            id=who.id, name=who.name, note=ran, enough=enough(0, MIN_RETURNS), **nothing
        )
    their_closes, their_equity, base = record(ran, ran.account.equity, upto)
    theirs = returns_of(their_equity, base)
    their_x = excess_of(ran, theirs, upto)
    common, mine_at, their_at = np.intersect1d(closes, their_closes, return_indices=True)
    a, b = r[mine_at], theirs[their_at]
    e = enough(len(common), MIN_RETURNS)
    if not e.ok:
        return CompareOut(
            id=who.id,
            name=who.name,
            enough=e,
            mine=None,
            theirs=None,
            mine_sharpe=None,
            theirs_sharpe=None,
            psr=None,
        )
    p = stats.psr(stats.moments(a - b), 0.0)
    return CompareOut(
        id=who.id,
        name=who.name,
        enough=e,
        mine=100 * (float(np.prod(1 + a)) - 1),
        theirs=100 * (float(np.prod(1 + b)) - 1),
        mine_sharpe=stats.moments(x[mine_at]).sharpe * math.sqrt(SESSIONS),
        theirs_sharpe=stats.moments(their_x[their_at]).sharpe * math.sqrt(SESSIONS),
        psr=None if math.isnan(p) else p,
    )
