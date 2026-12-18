r"""The ranking's run (QB8, ADR 0155): the panel read from the bars cache, the tests and the board's
odds in a worker process, the result stored for the screen.

**The panel.** The days are the market's (SPY's closed sessions) from ``WARM`` sessions before
January 1 of Settings > Quant's ``research_from`` (the features' warm-up) to the last one closed.
The stocks are every member of the S&P 500 with a stay in that span (``ResearchUniverse``) and the
trading universe's US stocks. Each symbol's daily bars are read from the cache, one at a time, and
only its adjusted closes on the panel's days are kept (nothing downloads here; offline, the
fixtures); a member whose bars are not its own (``research_missing``) is left out, and counted.

**Point in time.** A member counts in a day's test only on the days of its stays in the index; a
trading-universe stock outside the index counts on every day (it was chosen today: the survivorship
the screen states). A feature at day :math:`t` reads closes up to :math:`t` (each computed along the
stock's own bars), its forward return starts at :math:`t + 1` (``ranking.forward_returns``).

**The features** (the user's answer, 2026-12-12): the s-score against SPY and the sector's ETF
(QB1, Settings > Quant's window and half-life band), the 12-1 momentum and the 52-week high's
nearness (QB6, their defaults), and the beta against SPY over ``BETA_DAYS`` (``beta_vs``).

**The run** (Performance rules 1 to 5, QB_PLAN): the panel is read in the job's thread, then one
spawned worker process runs, in stages a Cancel can stop between, the features in chunks of
``CHUNK`` stocks, each feature's tests over the horizons (``ranking``), and the board's candidates
(``app.agent.ranking_board``). The gate is one pre-registered composite (the four features in
directions set before the data), tested one-sided with Benjamini-Hochberg over its horizons; each
feature alone is tested two-sided, BH over every (feature, horizon), as information. Each one's
tranche Sharpe is a trial (``app.api.trials``) under the test's settings. The board then gets
DT4's size and DT5's check on Settings > Day trading's account and today's entries, and QB2a's
limit on correlated candidates.
The result is stored with ``computed_at``, a hash of the panel and the settings' key (``app.db``,
read in a few milliseconds), each night's board beside it for the forward record. A run whose
memory would pass Settings > Storage's limit is refused.

**By itself**: as QB5's, a thread starts the job when a session closed after the stored one (once
most stocks' bars have it) or the settings moved; a failed or cancelled attempt waits for the next.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import multiprocessing
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import cast

import numpy as np
from pydantic import BaseModel, Field

from app.agent import ranking_board as rb
from app.analysis import beta, covariance
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.analysis import ranking as rk
from app.analysis.sectors import log_returns
from app.api import trials
from app.api.jobs import Job, Jobs, Tick
from app.api.relations_run import EPOCH, closed_days, finite, on_days, wait_for
from app.api.trade_size import VerdictOut, day_entries, verdict_out
from app.backtest.evaluation import FdrMethod, fdr
from app.data.adjust import dividend_adjust
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.research import Member, ResearchUniverse
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.benchmark import rolling_beta
from app.indicators.high_52w import nearness
from app.indicators.momentum import momentum
from app.indicators.residual_mr import MARKET, benchmark_of
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.settings import AppSettings, Quant
from app.models.symbols import SymbolInfo
from app.settings_live import background_seconds
from app.storage.documents import SCHEMA_VERSION, DocumentStore

logger = logging.getLogger(__name__)

JOB_KIND = "ranking"
DOCUMENT = "latest"
BOARD_PREFIX = "board-"
#: The features: (id, name, the direction set before the data: +1, higher ranks higher). The
#: s-score reverts (QB1), momentum persists (Jegadeesh-Titman), near the 52-week high leads
#: (George-Hwang), low beta beats high beta for its risk (Frazzini-Pedersen). The user's
#: answer (2026-12-12): these fixed signs make the composite one pre-registered hypothesis.
FEATURES: tuple[tuple[str, str, float], ...] = (
    ("s_score", "s-score vs SPY and sector (QB1)", -1.0),
    ("momentum", "12-1 momentum (QB6)", 1.0),
    ("high_52w", "52-week high nearness (QB6)", 1.0),
    ("beta", "Beta vs SPY, 60 days", -1.0),
)
SIGNS = tuple(sign for _, _, sign in FEATURES)
COMPOSITE = "composite"
YEAR, SKIP, BETA_DAYS = 252, 21, 60
#: Sessions before research_from's January 1 that the features warm up on.
WARM = YEAR + SKIP + 10
#: Stocks per stage of the features (a Cancel waits for one stage at most).
CHUNK = 100
#: A stock with bars on the newest session counts as caught up when this share of them has it.
CAUGHT_UP = 0.95
#: Bytes a cell of the panel may take over the run (the closes, four features and their copies
#: inside the index, the composite, a horizon's forward returns and ranks): the memory check's.
BYTES_A_CELL = 128
#: DT5's reasons that only a fresh price inside the window can settle (the board is made at night).
LATER: frozenset[str] = frozenset({"closed", "window", "no_price", "price_age"})
RECHECK = "Recheck with a fresh price inside the entry window before taking it"
SURVIVORSHIP = (
    "Point in time: an S&P 500 member counts only on its days in the index; a trading-universe "
    "stock outside it counts on every day (chosen today: survivorship)"
)


class RankingRunError(ChartLabError):
    status = 422
    code = "ranking_unavailable"


@dataclass(frozen=True, slots=True)
class Params:
    """What the run reads of the settings (its key is stored with the result)."""

    settings: AppSettings

    def key(self) -> str:
        q = self.settings.quant
        d = self.settings.day_trading
        part = {
            "ranking": [
                q.ranking_horizons,
                q.ranking_horizon,
                q.ic_min_stocks,
                q.ranking_quantiles,
                q.ranking_cost_bps,
                q.ranking_candidates,
                q.ranking_pool,
                q.ranking_max_rho,
                q.regime_days,
                q.plan_stop_sigma,
                q.plan_target_sigma,
                q.fdr_q,
                q.fdr_method,
                q.research_from,
                q.window,
                q.min_half_life,
                q.max_half_life,
                q.cov_window,
                q.board_bins,
            ],
            "probabilities": d.probabilities.model_dump(mode="json"),
            "sizing": d.sizing.model_dump(mode="json"),
            "check": d.check.model_dump(mode="json"),
            "regime": "chosen on the earlier half, judged on the later",  # QB-D26: older runs stale
        }
        text = json.dumps(part, sort_keys=True)
        return hashlib.sha1(text.encode()).hexdigest()[:12]  # noqa: S324 - a key

    def test_key(self) -> str:
        """What a test's result depends on besides the data (the measured spreads are data, as the
        bars): one trial per distinct setting."""
        q = self.settings.quant
        part = [q.ranking_cost_bps, q.ranking_quantiles, q.ic_min_stocks, q.research_from,
                q.window, q.min_half_life, q.max_half_life, "measured spreads"]  # fmt: skip
        return hashlib.sha1(json.dumps(part).encode()).hexdigest()[:8]  # noqa: S324 - a key

    @property
    def cost(self) -> float:
        """The round trip's cost as a log return (``ranking_cost_bps`` a side): a stock without
        a measured spread pays it."""
        return 2 * self.settings.quant.ranking_cost_bps / 1e4


def round_trip(spread: tuple[IntArray, FloatArray], flat: float) -> float:
    """A stock's round trip as a log return (QB-D2): its measured quoted spread (the median of
    its sampled days' medians, bps; A2b) where it has one, half of it a side, so the whole spread
    for the round trip; else ``flat`` (Cost a side, twice)."""
    days, bps = spread
    return float(np.median(bps)) / 1e4 if len(days) else flat


@dataclass(slots=True)
class Panel:
    days: IntArray  # days since 1970-01-01, ascending
    start: int  # the first day the tests count (research_from's January 1)
    symbols: list[str]
    infos: list[SymbolInfo]
    trading: FloatArray  # 1.0: a trading-universe stock (a board candidate)
    in_index: np.ndarray  # a research member (its days in the index are in ``member``)
    member: np.ndarray  # days x stocks: counts in that day's test (point in time)
    close: FloatArray  # days x stocks (adjusted; NaN: no bar)
    market: FloatArray  # SPY's closes
    sector: FloatArray  # days x stocks: each stock's sector ETF (NaN: none)
    cost: FloatArray  # each stock's round trip, a log return (``round_trip``)
    past: int = 0  # members with a stay in the span
    missing: int = 0  # of them, left out: bars not their own, or none yet
    left_out: dict[str, list[str]] = field(default_factory=dict[str, list[str]])

    def digest(self) -> str:
        h = hashlib.sha1(usedforsecurity=False)
        for a in (self.days, self.close, self.member, self.market, self.cost):
            h.update(np.ascontiguousarray(a).tobytes())
        h.update(json.dumps(self.symbols).encode())
        return h.hexdigest()[:16]


# ---------------------------------------------------------------- the worker's stages


def stock_features(
    close: FloatArray,
    market: FloatArray,
    sector: FloatArray,
    window: int,
    band: tuple[float, float],
) -> FloatArray:
    """One stock's four features (days x 4) along its own bars (its finite closes), NaN
    elsewhere. Each reads closes up to its day only."""
    out = np.full((len(close), len(FEATURES)), np.nan)
    ok = np.isfinite(close)
    if ok.sum() < 2:  # noqa: PLR2004 - a return needs two closes
        return out
    c, m, s = close[ok], market[ok], sector[ok]
    if np.isfinite(s).any():
        out[ok, 0] = beta.fit_closes(c, m, s, window, band).s
    out[ok, 1] = momentum(c, YEAR, SKIP)
    out[ok, 2] = nearness(c, c, YEAR)
    out[ok, 3] = rolling_beta(log_returns(c), log_returns(m), BETA_DAYS)
    return out


def features_stage(
    close: FloatArray,
    market: FloatArray,
    sector: FloatArray,
    window: int,
    band: tuple[float, float],
) -> FloatArray:
    """A chunk's features: days x stocks x 4."""
    cols = [
        stock_features(close[:, i], market, sector[:, i], window, band)
        for i in range(close.shape[1])
    ]
    return np.stack(cols, axis=1)


@dataclass(frozen=True, slots=True)
class Tested:
    h: int
    inference: rk.Inference
    median_n: float
    quantiles: rk.Quantiles
    sharpe: float


def tests_stage(
    f: FloatArray,
    close: FloatArray,
    horizons: Sequence[int],
    costs: FloatArray,
    q: int,
    min_n: int,
    sign: float,
) -> list[Tested]:
    """One feature's tests at each horizon (``ranking``'s docstring); the trial's tranches hold
    the top group in the direction ``sign`` set before the data; ``costs``: each stock's round
    trip."""
    out: list[Tested] = []
    for h in horizons:
        y = rk.forward_returns(close, h)
        ic = rk.daily_ic(f, y, min_n)
        inference = rk.newey_west(ic.ic, h)
        counted = ic.n[np.isfinite(ic.ic)]
        book = rk.tranches(rk.top(f, sign, q, min_n), close, costs, h)
        out.append(
            Tested(
                h,
                inference,
                float(np.median(counted)) if len(counted) else 0.0,
                rk.quantiles(f, y, costs, q, min_n),
                rk.sharpe(book),
            )
        )
    return out


# ---------------------------------------------------------------- what is stored


class FeatureTest(BaseModel):
    feature: str
    h: int = Field(description="The horizon, trading days")
    ic: float | None = Field(description="The mean daily rank-IC")
    t: float | None = Field(description="Its Newey-West t")
    p: float | None = Field(
        description="Two-sided for a feature alone; one-sided (the pre-registered direction) "
        "for the composite"
    )
    q: float | None = Field(
        description="Its BH (or BY) q-value: over every (feature, horizon), or over the "
        "composite's horizons"
    )
    passed: bool
    days: int = Field(description="Days with an IC (at least ic_min_stocks stocks)")
    lags: int
    stocks: float = Field(description="The median stocks a day the IC ran on")
    gross: list[float | None] = Field(
        description="Each quantile's mean forward return, lowest first"
    )
    net: list[float | None] = Field(
        description="The same, less each stock's round trip (its measured spread, or Cost a side)"
    )
    sharpe: float | None = Field(description="The top tranches' annual Sharpe (net): the trial")


class FeatureOut(BaseModel):
    id: str
    name: str
    used: bool = Field(description="Ranks the board: the composite passed at the board's horizon")
    sign: int = Field(description="Set before the data: +1 higher ranks higher, -1 lower")
    why: str = Field(description="Its own test at the board's horizon (information)")


class SourceRow(BaseModel):
    id: str
    name: str
    status: rb.Status
    why: str | None
    regime: bool
    skill: float | None = Field(description="Its Brier skill alone, out of sample")
    q: float | None = Field(description="Its q-value over the stack's sources")


class BoardRow(BaseModel):
    symbol: str
    name: str
    rank: int = Field(description="Its place in the composite's ranking of the candidates")
    score: float = Field(description="The composite")
    entry: float
    stop: float
    target: float
    p: float | None = Field(description="DT11's calibrated P(target before stop)")
    p_low: float | None
    p_high: float | None
    e_r: float | None = Field(description="Expected R net of costs")
    e_r_low: float | None
    e_r_high: float | None
    cost_r: float | None
    neither: float | None = Field(description="The past plays' share hitting neither side")
    labelled: int = Field(
        description="The out-of-sample plays the verdict is judged on (their later half, QB-D26)"
    )
    beats_constant: bool | None
    why: str | None
    units: float = Field(description="DT4's size (whole shares)")
    binding: ps.LimitId | None
    check: VerdictOut
    sources: list[SourceRow]


class Skipped(BaseModel):
    symbol: str
    e_r: float | None
    why: str


class RegimeOut(BaseModel):
    id: str
    name: str
    kept: int = Field(description="Candidates whose stack kept it")
    scored: int = Field(description="Candidates it was tested on")


class ForwardRow(BaseModel):
    as_of: date
    h: int
    stocks: int = Field(description="The board's candidates with both closes")
    board: float | None = Field(description="Their mean simple return over h, net of costs")
    universe: float | None = Field(description="The trading stocks' mean simple return, gross")


class LeftOut(BaseModel):
    reason: str
    count: int
    symbols: list[str]


class RankingSummary(BaseModel):
    computed_at: datetime
    as_of: date = Field(description="The last closed session the run saw")
    inputs: str = Field(description="A hash of the panel (the bars, the members, the symbols)")
    settings: str = Field(description="The key of the settings it read")
    first_day: date = Field(description="The tests' first day")
    horizons: list[int]
    horizon: int = Field(description="The board's")
    fdr_q: float
    fdr_method: FdrMethod
    cost_bps: float
    min_stocks: int
    stocks: int = Field(description="Stocks with bars in the panel")
    members: int = Field(description="Members of the S&P 500 on `as_of` with bars")
    past: int = Field(description="Members with a stay since the first day")
    missing: int = Field(description="Of them, left out: bars not their own, or none yet")
    survivorship: str
    left_out: list[LeftOut]
    tests: list[FeatureTest] = Field(description="Each feature alone (information)")
    composite: list[FeatureTest] = Field(description="The pre-registered composite: the gate")
    gate: bool = Field(description="The composite passed at the board's horizon: it ranks")
    features: list[FeatureOut]
    candidates: int = Field(description="Trading stocks with a composite on `as_of`")
    board: list[BoardRow]
    skipped: list[Skipped]
    board_note: str | None = Field(description="Why the board is empty, or a recheck")
    regime: list[RegimeOut]
    forward: list[ForwardRow]


# ---------------------------------------------------------------- the service


class Ranking:
    """The stored result, the job that makes it and the thread that starts it by itself."""

    def __init__(
        self,
        store: DocumentStore,
        service: BarService,
        queue: BackfillQueue,
        research: ResearchUniverse,
        universe: Universe,
        jobs: Jobs,
        trials_store: DocumentStore,
        entries: DocumentStore,
        settings: Callable[[], AppSettings],
        memory: Callable[[], float],
        *,
        thread: bool,
        spreads: Callable[[SymbolInfo], tuple[IntArray, FloatArray]] | None = None,
    ) -> None:
        self._store, self._service, self._queue = store, service, queue
        self._spreads = spreads
        self._research, self._universe, self._jobs = research, universe, jobs
        self._trials, self._entries = trials_store, entries
        self._settings, self._memory = settings, memory
        self._lock = threading.Lock()
        self._tried: tuple[str, date] | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if thread:
            self._thread = threading.Thread(target=self._loop, daemon=True, name="ranking")
            self._thread.start()

    # ------------------------------------------------------------ reading

    def summary(self) -> RankingSummary | None:
        found = self._store.get(DOCUMENT)
        return None if found is None else RankingSummary.model_validate(found[1]["summary"])

    def running(self) -> Job | None:
        job = self._jobs.last.get(JOB_KIND)
        return job if job is not None and job.ended is None else None

    def stale(self, summary: RankingSummary) -> bool:
        return summary.settings != Params(self._settings()).key()

    # ------------------------------------------------------------ the run

    def start(self) -> Job:
        with self._lock:
            return self.running() or self._jobs.start(JOB_KIND, self.run)

    def run(self, tick: Tick) -> RankingSummary:
        p = Params(self._settings())
        q = p.settings.quant
        panel = self._panel(p, tick)
        t, n = panel.close.shape
        if n == 0:
            raise RankingRunError("No stock has daily bars yet: they are downloading")
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
            try:
                feats = np.full((t, n, len(FEATURES)), np.nan)
                band = (q.min_half_life, q.max_half_life)
                for k in range(0, n, CHUNK):
                    cols = slice(k, k + CHUNK)
                    job = pool.submit(
                        features_stage,
                        panel.close[:, cols],
                        panel.market,
                        panel.sector[:, cols],
                        q.window,
                        band,
                    )
                    feats[:, cols] = wait_for(job, tick, 0.2 + 0.2 * k / n)
                masked = [np.where(panel.member, feats[:, :, j], np.nan) for j in range(len(SIGNS))]
                # The gate: the composite of the four in their set directions (higher: better).
                comp = wait_for(pool.submit(rk.composite, masked, SIGNS), tick, 0.4)
                tested: list[list[Tested]] = []
                for j, (f, sign) in enumerate(zip([*masked, comp], [*SIGNS, 1.0], strict=True)):
                    job = pool.submit(
                        tests_stage,
                        f,
                        panel.close,
                        q.ranking_horizons,
                        panel.cost,
                        q.ranking_quantiles,
                        q.ic_min_stocks,
                        sign,
                    )
                    tested.append(wait_for(job, tick, 0.4 + 0.3 * j / (len(SIGNS) + 1)))
                tick(0.7)
                tests, gate_tests, features = self._verdicts(tested, p)
                gate = any(x.passed and x.h == q.ranking_horizon for x in gate_tests)
                score = self._score(feats[-1], panel, gate)
                pool_ = self._pool(score, panel, q.ranking_pool)
                odds: list[rb.Odds] = []
                for c, i in enumerate(pool_):
                    try:
                        job = pool.submit(
                            rb.candidate,
                            panel.infos[i],
                            self._frames(panel.infos[i], int(panel.days[-1])),
                            q.ranking_horizon,
                            q,
                            p.settings.day_trading.probabilities,
                            float(panel.cost[i]),
                        )
                        odds.append(wait_for(job, tick, 0.7 + 0.25 * c / max(len(pool_), 1)))
                    except ChartLabError as e:  # one stock's history cannot sink the board
                        odds.append(rb.Odds(math.nan, math.nan, math.nan, math.nan, why=e.detail))
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        summary = self._summary(panel, p, (tests, gate_tests, gate), features, score, pool_, odds)
        self._save(summary, panel)
        tick(1.0)
        return summary

    def _verdicts(
        self, tested: list[list[Tested]], p: Params
    ) -> tuple[list[FeatureTest], list[FeatureTest], list[FeatureOut]]:
        """``tested``: each feature's tests, then the composite's. BH over the features' 16
        two-sided p (information) and, apart, over the composite's one-sided p (the gate); each
        (feature or composite, horizon)'s Sharpe is a trial under the tests' settings."""
        q = p.settings.quant
        ids = [fid for fid, _, _ in FEATURES]
        alone = [(ids[j], x, x.inference.p) for j, row in enumerate(tested[:-1]) for x in row]
        gate = [(COMPOSITE, x, rk.one_sided(x.inference.t)) for x in tested[-1]]
        tests, gate_tests = self._family(alone, q), self._family(gate, q)
        config = p.test_key()
        for fid, row in zip([*ids, COMPOSITE], tested, strict=True):
            sharpes = {f"h{x.h} {config}": x.sharpe for x in row if math.isfinite(x.sharpe)}
            if sharpes:
                trials.record(self._trials, f"qb8:{fid}", "research universe", sharpes)
        passed = any(x.passed and x.h == q.ranking_horizon for x in gate_tests)
        features: list[FeatureOut] = []
        for fid, name, sign in FEATURES:
            at = next(x for x in tests if x.feature == fid and x.h == q.ranking_horizon)
            why = feature_why(at, sign, q.ic_min_stocks)
            features.append(FeatureOut(id=fid, name=name, used=passed, sign=int(sign), why=why))
        return tests, gate_tests, features

    @staticmethod
    def _family(rows: list[tuple[str, Tested, float]], q: Quant) -> list[FeatureTest]:
        """One family's tests with its BH (or BY) q-values over the finite p."""
        pvals = np.array([pv for _, _, pv in rows])
        qv = np.full(len(rows), np.nan)
        ok = np.isfinite(pvals)
        if ok.any():
            qv[ok] = fdr(pvals[ok], q.fdr_method)
        return [
            FeatureTest(
                feature=fid,
                h=x.h,
                ic=finite(x.inference.mean),
                t=finite(x.inference.t),
                p=finite(pv),
                q=finite(qq),
                passed=math.isfinite(qq) and qq <= q.fdr_q,
                days=x.inference.days,
                lags=x.inference.lags,
                stocks=x.median_n,
                gross=[finite(v) for v in x.quantiles.gross],
                net=[finite(v) for v in x.quantiles.net],
                sharpe=finite(x.sharpe),
            )
            for (fid, x, pv), qq in zip(rows, qv.tolist(), strict=True)
        ]

    @staticmethod
    def _score(last: FloatArray, panel: Panel, gate: bool) -> FloatArray:
        """The composite on the last day over the members then and the trading stocks (NaN:
        the gate failed)."""
        if not gate:
            return np.full(len(panel.symbols), np.nan)
        seen = panel.member[-1] | (panel.trading > 0)
        rows = [np.where(seen, last[:, j], np.nan)[None, :] for j in range(len(SIGNS))]
        return rk.composite(rows, SIGNS)[0]

    @staticmethod
    def _pool(score: FloatArray, panel: Panel, size: int) -> list[int]:
        idx = np.argsort(-np.nan_to_num(score, nan=-np.inf)).tolist()
        return [i for i in idx if panel.trading[i] > 0 and math.isfinite(score[i])][:size]

    def due(self) -> tuple[str, date] | None:
        """As QB5's: the attempt to start by itself, or None."""
        if self.running() is not None:
            return None
        market = self._universe.resolve(MARKET)
        frame = None if market is None else self._frame(market, 5)
        last = (
            np.zeros(0, np.int64) if frame is None else closed_days(frame.time // SECONDS_PER_DAY)
        )
        if len(last) == 0:
            return None
        newest = date.fromordinal(int(last[-1]) + EPOCH)
        attempt = (Params(self._settings()).key(), newest)
        summary = self.summary()
        if attempt == self._tried or (
            summary is not None and newest <= summary.as_of and not self.stale(summary)
        ):
            return None
        if (summary is None or newest > summary.as_of) and not self._caught_up(newest):
            return None
        return attempt

    def _caught_up(self, newest: date) -> bool:
        """Most trading stocks with bars have one on ``newest`` (the research members are read
        again after each close, as QB5's)."""
        frames = [self._frame(info, 1) for info in self._trading()]
        have = [f for f in frames if f is not None]
        day = newest.toordinal() - EPOCH
        fresh = sum(int(f.time[-1]) // SECONDS_PER_DAY >= day for f in have)
        return len(have) > 0 and fresh >= CAUGHT_UP * len(have)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5)

    def _loop(self) -> None:
        self._stop.wait(90)  # not at the start, and after QB5's
        while not self._stop.is_set():
            try:
                attempt = self.due()
                if attempt is not None:
                    self._tried = attempt
                    self.start()
            except Exception:
                logger.exception("Starting the ranking run failed")
            self._stop.wait(background_seconds(self._settings))

    # ------------------------------------------------------------ the panel

    def _frame(self, info: SymbolInfo, tail: int | None = None) -> BarFrame | None:
        """The symbol's daily bars, split and dividend adjusted (None: none yet)."""
        try:
            if self._queue.live:
                cached = self._queue.daily(info, tail)
                frame = None if cached is None else cached.frame
            else:
                frame = self._service.daily(info).frame
                frame = frame if tail is None else frame.take(slice(-tail, None))
        except ChartLabError:
            return None
        return None if frame is None or len(frame) == 0 else dividend_adjust(frame)

    def _frames(self, info: SymbolInfo, last: int) -> dict[str, BarFrame]:
        """What one candidate's odds read: its bars, SPY's, its sector ETF's, the regime ETFs',
        up to the day ``last`` (the panel's last closed session: never a forming bar, QB-D25)."""
        etf = benchmark_of(info)
        names = {info.symbol, MARKET, *rb.REGIME_SYMBOLS, *([etf] if etf else [])}
        out: dict[str, BarFrame] = {}
        for name in names:
            found = info if name == info.symbol else self._universe.resolve(name)
            frame = None if found is None else self._frame(found)
            if frame is not None:
                frame = frame.take(frame.time // SECONDS_PER_DAY <= last)
            if frame is not None and len(frame):
                out[name] = frame
        if info.symbol not in out:
            raise RankingRunError(f"No daily bars of {info.symbol}")
        return out

    def _spread(self, info: SymbolInfo) -> tuple[IntArray, FloatArray]:
        """The stock's sampled days and their median quoted spreads (A2b; none: not sampled)."""
        none = (np.zeros(0, dtype=np.int64), np.zeros(0))
        if self._spreads is None:
            return none
        try:
            return self._spreads(info)
        except ChartLabError:
            return none

    def _trading(self) -> list[SymbolInfo]:
        return [
            s
            for s in self._universe.symbols
            if s.type == "stock" and s.currency == "USD" and calendar_for(s) == "nyse"
        ]

    def _panel(self, p: Params, tick: Tick) -> Panel:  # noqa: PLR0915 - one pass, in order
        q = p.settings.quant
        market = self._universe.resolve(MARKET)
        spy = None if market is None else self._frame(market)
        if spy is None:
            raise RankingRunError(f"No daily bars of {MARKET} yet: they are downloading")
        all_days = closed_days(spy.time // SECONDS_PER_DAY)
        first = date(q.research_from, 1, 1).toordinal() - EPOCH
        k = int(np.searchsorted(all_days, first))
        days = all_days[max(0, k - WARM) :]
        start = k - max(0, k - WARM)
        need = q.ranking_horizon + rk.LAG + 2
        if len(days) - start < need:
            raise RankingRunError(f"{MARKET} has too few closed sessions since {q.research_from}")
        end = date.fromordinal(int(days[-1]) + EPOCH)
        since = date.fromordinal(int(days[start]) + EPOCH)
        members = {
            m.info.symbol: m
            for m in self._research.members
            if any(s.first <= end and (s.last is None or s.last >= since) for s in m.stays)
        }
        trading = {s.symbol: s for s in self._trading()}
        infos = {**{s: m.info for s, m in members.items()}, **trading}
        cells = len(days) * len(infos)
        if BYTES_A_CELL * cells > self._memory():
            raise RankingRunError(
                f"{fmt(len(infos), 'count')} stocks over {fmt(len(days), 'count')} days need "
                f"about {fmt(BYTES_A_CELL * cells / 1e9, 'number')} GB, "
                f"{fmt(self._memory() / 1e9, 'number')} GB at most (Settings > Storage)"
            )
        missing = self._queue.research_missing()
        etf_close: dict[str, FloatArray] = {}
        symbols: list[str] = []
        kept: list[SymbolInfo] = []
        columns: list[FloatArray] = []
        sectors: list[FloatArray] = []
        masks: list[np.ndarray] = []
        costs: list[float] = []
        left: dict[str, list[str]] = {}
        gone = 0
        for c, (symbol, info) in enumerate(infos.items()):
            if c % 50 == 0:
                tick(0.2 * c / max(len(infos), 1))
            member = members.get(symbol)
            frame = None
            if symbol in missing:
                left.setdefault("missing from the research universe (QB4)", []).append(symbol)
            else:
                frame = self._frame(info)
                if frame is None:
                    left.setdefault("no daily bars yet", []).append(symbol)
            if frame is None:
                gone += member is not None
                continue
            etf = benchmark_of(info)
            if etf is not None and etf not in etf_close:
                found = self._universe.resolve(etf)
                ef = None if found is None else self._frame(found)
                etf_close[etf] = np.full(len(days), np.nan) if ef is None else on_days(days, ef)
            symbols.append(symbol)
            kept.append(info)
            columns.append(on_days(days, frame))
            sectors.append(etf_close[etf] if etf is not None else np.full(len(days), np.nan))
            masks.append(np.ones(len(days), bool) if member is None else _held(days, member))
            costs.append(round_trip(self._spread(info), p.cost))
        member = np.column_stack(masks) if masks else np.zeros((len(days), 0), bool)
        member[:start] = False
        return Panel(
            days=days,
            start=start,
            symbols=symbols,
            infos=kept,
            trading=np.array([float(s in trading) for s in symbols]),
            in_index=np.array([s in members for s in symbols], dtype=bool),
            member=member,
            close=np.column_stack(columns) if columns else np.zeros((len(days), 0)),
            market=on_days(days, spy),
            sector=np.column_stack(sectors) if sectors else np.zeros((len(days), 0)),
            cost=np.array(costs, dtype=np.float64),
            past=len(members),
            missing=gone,
            left_out=left,
        )

    # ------------------------------------------------------------ the board and storing

    def _board(
        self,
        panel: Panel,
        p: Params,
        score: FloatArray,
        pool_: list[int],
        odds: list[rb.Odds],
    ) -> tuple[list[BoardRow], list[Skipped], str | None]:
        """Ranked by E[R], limited by the correlation, each sized (DT4) and checked (DT5)."""
        q, d = p.settings.quant, p.settings.day_trading
        skipped: list[Skipped] = []
        ranked: list[int] = []
        for k, o in enumerate(odds):
            if math.isfinite(o.e_r):
                ranked.append(k)
            else:
                skipped.append(Skipped(symbol=panel.symbols[pool_[k]], e_r=None,
                                       why=o.why or "no calibrated odds"))  # fmt: skip
        ranked.sort(key=lambda k: -odds[k].e_r)
        rho, measured = _correlation(panel.close[:, [pool_[k] for k in ranked]], q.cov_window)
        order = [r for r in range(len(ranked)) if measured[r]]
        taken = rk.pick(order, rho, q.ranking_max_rho, q.ranking_candidates)
        names = [panel.symbols[pool_[k]] for k in ranked]
        for r, k in enumerate(ranked):
            if r not in taken:
                why = _left_off(r, taken, measured[r], rho, names, q)
                skipped.append(Skipped(symbol=names[r], e_r=odds[k].e_r, why=why))
        now = time.time()
        rows: list[BoardRow] = []
        rechecked = False
        booked = day_entries(self._entries, now)
        for r in taken:
            k = ranked[r]
            i, o = pool_[k], odds[k]
            info = panel.infos[i]
            today = pt.trading_day(info, now)
            entries = [
                pt.Entry(
                    e.symbol,
                    1 if e.side == "long" else -1,
                    e.entry,
                    e.stop,
                    e.units,
                    True,
                    e.units * abs(e.entry - e.stop),
                )
                for e in booked
                if e.day == today
            ]
            mine = self._frame(info)
            rho_e = [_rho(mine, self._frame_of(e.symbol), d.sizing.correlation_days, now)
                     for e in entries]  # fmt: skip
            open_, open_rho = pt.open_bet(entries, rho_e, 1)
            s = d.sizing
            sized = ps.size(side=1, entry=o.entry, stop=o.stop, target=o.target, fresh=None,
                            immediate=False, account=s.account, cash=s.cash or s.account, s=s,
                            edge=None, open_=open_, rho=open_rho, kelly_rows=False)  # fmt: skip
            ticket = pt.Ticket(info.symbol, 1, o.entry, o.stop, o.target, sized.units, 0.0,
                               level=sized.ladder.level, rho=tuple(rho_e))  # fmt: skip
            v = pt.check(ticket, entries, info, now, s.account, s, d.check)
            reasons = tuple(x for x in v.reasons if x.code not in LATER)
            rechecked = rechecked or len(reasons) < len(v.reasons)
            v = pt.Verdict(
                not any(x.block for x in reasons), v.exit, reasons, v.loss, v.day_risk,
                v.correlated,
            )  # fmt: skip
            rows.append(
                BoardRow(
                    symbol=info.symbol,
                    name=info.name,
                    rank=k + 1,  # pool_ is in the composite's order
                    score=float(score[i]),
                    entry=o.entry,
                    stop=o.stop,
                    target=o.target,
                    p=finite(o.p),
                    p_low=finite(o.p_low),
                    p_high=finite(o.p_high),
                    e_r=finite(o.e_r),
                    e_r_low=finite(o.e_r_low),
                    e_r_high=finite(o.e_r_high),
                    cost_r=finite(o.cost_r),
                    neither=finite(o.neither),
                    labelled=o.labelled,
                    beats_constant=o.beats_constant,
                    why=o.why,
                    units=sized.units,
                    binding=sized.binding,
                    check=verdict_out(v),
                    sources=[SourceRow.model_validate(x, from_attributes=True) for x in o.sources],
                )
            )
        note = RECHECK if rechecked else None
        if not pool_:
            note = "No candidate: the composite did not pass the test, or no trading stock has one"
        elif not rows:
            note = "No candidate has calibrated odds yet"
        return rows, skipped, note

    def _frame_of(self, symbol: str) -> BarFrame | None:
        info = self._universe.resolve(symbol)
        return None if info is None else self._frame(info)

    def _summary(
        self,
        panel: Panel,
        p: Params,
        verdict: tuple[list[FeatureTest], list[FeatureTest], bool],
        features: list[FeatureOut],
        score: FloatArray,
        pool_: list[int],
        odds: list[rb.Odds],
    ) -> RankingSummary:
        q = p.settings.quant
        board, skipped, note = self._board(panel, p, score, pool_, odds)
        regime = [
            RegimeOut(
                id=rid,
                name=name,
                kept=sum(any(s.id == rid and s.status == "kept" for s in o.sources) for o in odds),
                scored=sum(any(s.id == rid for s in o.sources) for o in odds),
            )
            for rid, name, _, _ in rb.REGIME
        ]
        as_of = date.fromordinal(int(panel.days[-1]) + EPOCH)
        left = [LeftOut(reason=k, count=len(v), symbols=v[:50]) for k, v in panel.left_out.items()]
        return RankingSummary(
            computed_at=datetime.now(UTC),
            as_of=as_of,
            inputs=panel.digest(),
            settings=p.key(),
            first_day=date.fromordinal(int(panel.days[panel.start]) + EPOCH),
            horizons=list(q.ranking_horizons),
            horizon=q.ranking_horizon,
            fdr_q=q.fdr_q,
            fdr_method=q.fdr_method,
            cost_bps=q.ranking_cost_bps,
            min_stocks=q.ic_min_stocks,
            stocks=len(panel.symbols),
            members=int((panel.member[-1] & panel.in_index).sum()),
            past=panel.past,
            missing=panel.missing,
            survivorship=SURVIVORSHIP,
            left_out=left,
            tests=verdict[0],
            composite=verdict[1],
            gate=verdict[2],
            features=features,
            candidates=int(np.isfinite(score[panel.trading > 0]).sum()),
            board=board,
            skipped=skipped,
            board_note=note,
            regime=regime,
            forward=self._forward(panel, p),
        )

    def _forward(self, panel: Panel, p: Params) -> list[ForwardRow]:
        """Each stored board's realised return once its horizon has closed (newest first), net
        of the cost stored with it (QB-D5; a board stored before QB10 pays the current flat
        setting)."""
        where = {s: i for i, s in enumerate(panel.symbols)}
        trading = np.flatnonzero(panel.trading > 0)
        out: list[ForwardRow] = []
        for name, _, _, doc in self._store.list():
            if not name.startswith(BOARD_PREFIX):
                continue
            day = date.fromisoformat(str(doc["as_of"])).toordinal() - EPOCH
            h = cast("int", doc["h"])
            t = int(np.searchsorted(panel.days, day))
            if t >= len(panel.days) or panel.days[t] != day or t + rk.LAG + h >= len(panel.days):
                continue
            a, b = panel.close[t + rk.LAG], panel.close[t + rk.LAG + h]
            simple = b / a - 1
            n, board = _mean(
                simple[[where[s] for s in cast("list[str]", doc["symbols"]) if s in where]]
            )
            _, universe = _mean(simple[trading])
            cost = float(cast("float", doc.get("cost", p.cost)))
            net = None if board is None else board - cost
            out.append(ForwardRow(as_of=date.fromordinal(day + EPOCH), h=h, stocks=n,
                                  board=net, universe=universe))  # fmt: skip
        return sorted(out, key=lambda r: r.as_of, reverse=True)

    def _save(self, summary: RankingSummary, panel: Panel) -> None:
        where = {s: i for i, s in enumerate(panel.symbols)}
        held = [where[r.symbol] for r in summary.board if r.symbol in where]
        for name, doc in (
            (f"{BOARD_PREFIX}{summary.as_of.isoformat()}", {
                "as_of": summary.as_of.isoformat(),
                "h": summary.horizon,
                "symbols": [r.symbol for r in summary.board],
                # The mean round trip of its candidates, as the forward record pays it (QB-D5).
                "cost": float(panel.cost[held].mean()) if held else 0.0,
            }),
            (DOCUMENT, {"summary": summary.model_dump(mode="json")}),
        ):  # fmt: skip
            found = self._store.get(name)
            revision = 0 if found is None else found[0]
            self._store.put(name, revision, {"schema_version": SCHEMA_VERSION, **doc})


def feature_why(at: FeatureTest, sign: float, min_stocks: int) -> str:
    """A feature's line at the board's horizon: why it was not tested, or how it did alone."""
    days = fmt(at.h, "count")
    if at.ic is None or at.days == 0:
        return f"alone: not tested, under {fmt(min_stocks, 'count')} stocks a day"
    if at.p is None:
        return "alone: not tested, too few IC days or no spread"
    if (at.ic > 0) != (sign > 0):
        return f"alone: its IC at {days} days runs against the direction set"
    if at.passed:
        return f"alone: passes at {days} days"
    return f"alone: q {fmt(at.q or 1.0, 'stat')} at {days} days"


def _held(days: IntArray, member: Member) -> np.ndarray:
    """The days of the member's stays in the index (both ends inclusive)."""
    out = np.zeros(len(days), bool)
    for s in member.stays:
        first = s.first.toordinal() - EPOCH
        last = math.inf if s.last is None else s.last.toordinal() - EPOCH
        out |= (days >= first) & (days <= last)
    return out


def _correlation(close: FloatArray, window: int) -> tuple[FloatArray, np.ndarray]:
    """Ledoit-Wolf's correlation (QB2a) of the columns' daily log returns over the last
    ``window`` days on which every kept column has one, and which columns are kept. While under
    DT16's ``MIN_RHO_RETURNS`` such days remain (two returns would always give +-1), the column
    with the fewest returns is dropped (NaN: not measured), so one stock's gaps blank no other."""
    n = close.shape[1]
    r = log_returns(close[-window - 1 :])[1:]
    fin = np.isfinite(r)
    ok = fin.sum(axis=0) >= ps.MIN_RHO_RETURNS
    while ok.sum() > 1 and fin[:, ok].all(axis=1).sum() < ps.MIN_RHO_RETURNS:
        ok[int(np.argmin(np.where(ok, fin.sum(axis=0), np.inf)))] = False
    rho = np.full((n, n), np.nan)
    rows = r[fin[:, ok].all(axis=1)][:, ok]
    if ok.sum() == 1:
        rho[ok, ok] = 1.0
    elif len(rows) >= ps.MIN_RHO_RETURNS:
        cov, _ = covariance.ledoit_wolf(rows)
        sd = np.sqrt(np.diag(cov))
        with np.errstate(invalid="ignore", divide="ignore"):
            rho[np.ix_(ok, ok)] = cov / np.outer(sd, sd)
    return rho, ok & np.isfinite(np.diag(rho))


def _left_off(
    r: int, taken: list[int], measured: bool, rho: FloatArray, names: list[str], q: Quant
) -> str:
    """Why the board's ``r``-th by E[R] is not on it."""
    if not measured:
        return "too few recent days with the others to measure its correlation"
    close_to = [t for t in taken if t < r and not rho[r, t] < q.ranking_max_rho]
    if not close_to:
        return f"the board is full ({fmt(q.ranking_candidates, 'count')})"
    t = max(close_to, key=lambda t: np.nan_to_num(rho[r, t], nan=1.0))
    rho_t = f" ({fmt(rho[r, t], 'number')})" if math.isfinite(rho[r, t]) else ""
    return f"correlated with {names[t]}{rho_t}"


def _mean(x: FloatArray) -> tuple[int, float | None]:
    x = x[np.isfinite(x)]
    return len(x), float(x.mean()) if len(x) else None


def _rho(a: BarFrame | None, b: BarFrame | None, days: int, now: float) -> float:
    return math.nan if a is None or b is None else ps.daily_rho(a, b, days, int(now))
