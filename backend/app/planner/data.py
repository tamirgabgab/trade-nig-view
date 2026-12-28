"""Loads what the market account needs: daily bars of any Yahoo ticker, the shekel rate, the
CPI, and fills from intraday bars when a deposit has a time of day.

* **Tickers.** A universe symbol is used as it is; any other ticker becomes an ad-hoc symbol in
  the currency the request states. A ``.TA`` ticker is a Tel Aviv one whatever the request says:
  shekels, Jerusalem time, the exchange's hours. Yahoo quotes Tel Aviv shares in agorot; they
  are read in shekels (``app.data.providers.yahoo.in_agorot``), and the unit cancels between
  buying and selling anyway.
* **USD/ILS** (:func:`usd_ils`, the app's one source of the dollar rate, DEF5, ADR 0129): the
  Bank of Israel's official rate, with Yahoo's market rate (``ILS=X``, daily closes) only on the
  days after its last one (today, before it is published) or all along when it cannot be read
  (``boi``, the default); Yahoo's with the Bank of Israel's before Yahoo's first day (``yahoo``,
  the Market plan's before DEF5); or the Bank of Israel's alone, Yahoo's only when it cannot be
  read (``official``: the Equity tab's before DEF5, and the paper accounts' rate,
  :func:`official_usd_ils`). Either way the series is the Bank of Israel's before ``market_from``
  and Yahoo's from it. A bar's rate is the last one on or before its day.
* **A deposit with a time** is bought on the exchange's date of that instant (23:00 in
  Honolulu is the next day in New York), or on the next one when it is after that day's close,
  and filled from the finest intraday bar that contains it (1m, then 5m, then 1h; the fill model
  runs inside that bar). Without such a bar, the time becomes a position inside the daily bar:
  the fraction of the exchange's cash session that has passed (0 before the open). A deposit
  after the close, or on a day without trading, buys at the next bar's open: never at a price
  from before it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal, Protocol
from zoneinfo import ZoneInfo

import numpy as np

from app.data.bar_service import HISTORY_START, BarService
from app.data.issuers import Issuer, issuer_of
from app.data.providers.alpaca import AlpacaProvider
from app.data.synthetic import is_placeholder
from app.data.universe import Universe
from app.errors import DataUnavailableError, IntervalUnavailableError
from app.macro.service import CachedSeries
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.planner import INFLATION_MEAN_PCT, INFLATION_MODE, InflationMode
from app.models.symbols import SymbolInfo, parse_session_start
from app.models.synthetic import PREFIX as SYNTHETIC_PREFIX
from app.models.synthetic import is_pair, is_synthetic
from app.planner.deposits import Deposit, day_number
from app.planner.fills import fill_prices
from app.planner.inflation import HISTORICAL_FROM, CpiPath, assumed_cpi, historical_cpi
from app.planner.market import AssetData, FillSpec, PlanError
from app.planner.rates_path import RateScenario, scenario_path

TICKER = re.compile(r"^[A-Za-z0-9.^=\-]{1,20}$")
USD_ILS = "ILS=X"
#: The Bank of Israel's official rate, a macro series (``app.macro.series``).
USD_ILS_BOI = "usd_ils_boi"
US_CASH_HOURS = "09:30-16:00"
#: Tel Aviv: approximate, from secondary sources (see ``config/universe.toml``).
TASE_HOURS = {"cash_hours": "09:59-17:14", "friday_hours": "10:00-14:00"}
INTRADAY_BASES = (Interval.MIN1, Interval.MIN5, Interval.H1)
DIVIDEND_TOLERANCE = 1e-9
FRIDAY = 4


class Macro(Protocol):
    """Where the macro series come from: ``MacroService``, or a copy kept for one request."""

    def get(self, series: str) -> CachedSeries: ...


class MacroMemo:
    """Each series loaded once: a study reads the same ones for hundreds of windows."""

    def __init__(self, macro: Macro) -> None:
        self._macro = macro
        self._loaded: dict[str, CachedSeries] = {}

    def get(self, series: str) -> CachedSeries:
        if series not in self._loaded:
            self._loaded[series] = self._macro.get(series)
        return self._loaded[series]


@dataclass(frozen=True, slots=True)
class InflationSpec:
    """Which index a plan uses: the assumed model's parameters, or the actual one; a rate and
    inflation scenario, when there is one, replaces both (and every Bank of Israel rate)."""

    mode: InflationMode = INFLATION_MODE
    mean: float = INFLATION_MEAN_PCT / 100
    sd: float = 0.0
    persistence: float = 0.0
    #: Draw a path; None: the mean path.
    seed: int | None = None
    scenario: RateScenario | None = None


def cpi_path(
    spec: InflationSpec,
    first_day: int,
    last_day: int,
    macro: Macro,
    *,
    anchor: int | None = None,
    cover: int | None = None,
) -> CpiPath:
    """The plan's index over ``first_day .. last_day``: **the one place every reader of the CPI
    and the Bank of Israel rate gets them from** (ADR 0093). A scenario starts on ``anchor``
    (default the first day) and must reach ``cover`` (the plan's end; default the last day)."""
    if spec.scenario is not None:
        return scenario_path(
            spec.scenario,
            first_day if anchor is None else anchor,
            last_day,
            last_day if cover is None else cover,
            macro,
        )
    if spec.mode == "historical":
        if first_day < HISTORICAL_FROM:
            raise PlanError("The historical CPI is used from 1994 on: start later or assume one")
        return historical_cpi(macro.get("cpi").data)
    rng = None if spec.seed is None else np.random.default_rng(spec.seed)
    return assumed_cpi(
        first_day, last_day, mu=spec.mean, sigma=spec.sd, phi=spec.persistence, rng=rng
    )


@dataclass(frozen=True, slots=True)
class AssetRequest:
    symbol: str
    weight: float = 1.0
    currency: str = "USD"
    dividend_yield: float = 0.0
    #: The tax withheld abroad on its dividends (a fraction).
    withheld: float = 0.0
    #: What the user says it is to the tax (None: what the universe suggests).
    issuer: Issuer | None = None


@dataclass(frozen=True, slots=True)
class LoadedAsset:
    info: SymbolInfo
    data: AssetData
    has_dividends: bool
    #: Its refresh failed: the bars are those of an earlier day. Not of a stock that Yahoo no longer
    #: lists, whose bars are kept from Alpaca (``BarService.research_daily``): it has no newer ones.
    stale: bool = False


#: The dollar rate's sources (``usd_ils``); a request's ``None`` is its screen's before DEF5.
FxSource = Literal["boi", "yahoo", "official"]


@dataclass(frozen=True, slots=True)
class FxSeries:
    days: IntArray
    values: FloatArray
    #: The first day served by Yahoo's market rate (None: the Bank of Israel all along).
    market_from: int | None
    warnings: tuple[str, ...] = ()
    source: FxSource = "boi"

    def on(self, days: IntArray) -> FloatArray:
        """The rate of each day: the last one on or before it (NaN before the first)."""
        index = np.searchsorted(self.days, days, side="right") - 1
        return np.where(index >= 0, self.values[np.maximum(index, 0)], np.nan)


def rate_on(fx: FxSeries | None, day: int) -> float | None:
    """The rate of ``day`` (a total's, for Settings' home currency: DEF5); None: none."""
    if fx is None:
        return None
    rate = float(fx.on(np.array([day], dtype=np.int64))[0])
    return rate if math.isfinite(rate) else None


def asset_info(universe: Universe, request: AssetRequest) -> SymbolInfo:
    known = universe.resolve(request.symbol)
    if known is not None and is_pair(known):
        raise PlanError(
            f"{known.display} is a pair of two symbols (a ratio or a spread): it cannot be bought"
            " or held, so a plan cannot use it"
        )
    if known is not None:
        return known
    symbol = request.symbol.strip().upper()
    if symbol.startswith(SYNTHETIC_PREFIX):
        raise PlanError(f"{symbol} was a synthetic symbol and has been deleted")
    if not TICKER.fullmatch(symbol):
        raise PlanError(f"'{request.symbol}' is not a ticker")
    info = SymbolInfo(
        symbol=symbol,
        display=symbol,
        name=symbol,
        type="index" if symbol.startswith("^") else "stock",  # Yahoo's index tickers
        group="",
        exchange="",
        currency=request.currency,
    )
    if symbol.endswith(".TA"):
        return info.model_copy(
            update={"exchange": "TASE", "currency": "ILS", "timezone": "Asia/Jerusalem"}
            | TASE_HOURS
        )
    return info


def official_usd_ils(macro: Macro) -> FxSeries:
    """The Bank of Israel's official shekels per dollar alone (an account's rate, ADR 0081)."""
    official = macro.get(USD_ILS_BOI).data
    return FxSeries(official.days, official.values, None, (), "official")


def usd_ils(
    service: BarService, macro: Macro, universe: Universe, source: FxSource = "boi"
) -> FxSeries:
    """Shekels per dollar by day, from ``source`` (module docstring)."""
    warnings: list[str] = []
    official = market = None
    try:
        cached = macro.get(USD_ILS_BOI)
        official = cached.data
        warnings.extend(cached.warnings)
    except DataUnavailableError as exc:
        warnings.append(f"Bank of Israel USD/ILS unavailable, Yahoo's rate is used: {exc.detail}")
    if official is not None and source == "official":
        return FxSeries(official.days, official.values, None, tuple(warnings), source)
    try:
        info = asset_info(universe, AssetRequest(USD_ILS, currency="ILS"))
        market = service.daily(info).frame
    except DataUnavailableError as exc:
        warnings.append(f"Yahoo USD/ILS unavailable, the Bank of Israel rate is used: {exc.detail}")
    if market is None or len(market) == 0:
        if official is None:
            raise DataUnavailableError("No USD/ILS rate: " + "; ".join(warnings))
        return FxSeries(official.days, official.values, None, tuple(warnings), source)
    market_days = market.time // SECONDS_PER_DAY
    if official is None or len(official.days) == 0:
        return FxSeries(market_days, market.close, int(market_days[0]), tuple(warnings), source)
    # The day from which Yahoo serves: its first (``yahoo``), or the first after the Bank of
    # Israel's last (``boi``).
    switch = int(market_days[0]) if source == "yahoo" else int(official.days[-1]) + 1
    before, after = official.days < switch, market_days >= switch
    first = int(market_days[after][0]) if after.any() else None
    return FxSeries(
        np.concatenate((official.days[before], market_days[after])),
        np.concatenate((official.values[before], market.close[after])),
        first,
        tuple(warnings),
        source,
    )


def load_asset(
    service: BarService, universe: Universe, request: AssetRequest, fx: FxSeries | None,
    after: int | None = None,
) -> LoadedAsset:  # fmt: skip
    """The asset's whole daily history (unadjusted prices and the dividend factor); ``after`` (a
    close, UTC seconds): read once a day and after it, and from the first year there is, where the
    research universe keeps its stocks from 2016 on (``BarService.research_daily``)."""
    info = asset_info(universe, request)
    if after is None or is_synthetic(info):
        cached = service.daily(info)
    else:
        cached = service.research_daily(info, HISTORY_START, after=after)
    if is_placeholder(cached.warnings):  # a shuffled copy without its source: not real bars
        raise PlanError(f"{info.symbol}: {cached.warnings[0]}")
    frame = cached.frame
    if len(frame) == 0:
        raise DataUnavailableError(f"No daily bars for {info.symbol}")
    days = frame.time // SECONDS_PER_DAY
    factor = frame.adj_close / frame.close
    if fx is None or info.currency == "ILS":
        rate = np.ones(len(days))
    elif info.currency == "USD":
        rate = fx.on(days)
    else:
        raise PlanError(
            f"{info.symbol} is priced in {info.currency}: only USD and ILS are supported"
        )
    issuer = request.issuer or issuer_of(info, universe.resolve)
    data = AssetData(
        info.symbol,
        request.weight,
        days,
        frame.open,
        frame.high,
        frame.low,
        frame.close,
        factor,
        rate,
        request.dividend_yield,
        withheld=request.withheld,
        # In dollars as they are (no rate), the rate's index leaves the dollar gain: the same.
        foreign=info.currency == "USD",
        abroad=issuer.abroad,
        fund=issuer.israeli_fund,
    )
    stale = cached.stale and cached.source != AlpacaProvider.id
    return LoadedAsset(info, data, bool(np.ptp(factor) > DIVIDEND_TOLERANCE), stale)


def session_fraction(info: SymbolInfo, bar_day: date, instant: datetime) -> float:
    """Where ``instant`` falls in the exchange's cash session of ``bar_day``, the day of the bar
    the purchase lands on (0 .. 1; NaN for markets without a cash session: futures, forex).

    An instant before that day (a weekend or holiday deposit, or an evening before the session)
    is 0: the purchase waits for the open.
    """
    if info.session_start is not None:
        return float("nan")
    local = instant.astimezone(ZoneInfo(info.timezone))
    if local.date() != bar_day:
        return 0.0 if local.date() < bar_day else 1.0
    friday = info.friday_hours if bar_day.weekday() == FRIDAY else None
    start, _, end = (friday or info.cash_hours or US_CASH_HOURS).partition("-")
    opened, closed = parse_session_start(start), parse_session_start(end)
    minutes = local.hour * 60 + local.minute + local.second / 60
    return float(np.clip((minutes - opened) / (closed - opened), 0.0, 1.0))


def timed_fills(
    service: BarService,
    assets: Sequence[LoadedAsset],
    deposits: Sequence[Deposit],
    timezone: str,
    fill: FillSpec,
) -> tuple[FloatArray, FloatArray, IntArray]:
    """``(session_t, fill_override, buy_days)`` for ``run_market``: NaN where a deposit has no
    time, and its own day."""
    session_t = np.full((len(deposits), len(assets)), np.nan)
    override = np.full((len(deposits), len(assets)), np.nan)
    own = np.array([day_number(d.day) for d in deposits], dtype=np.int64)
    buy_days: IntArray = np.repeat(own[:, None], len(assets), axis=1)
    timed = [(j, d) for j, d in enumerate(deposits) if d.at is not None]
    if not timed:
        return session_t, override, buy_days
    zone = ZoneInfo(timezone)
    for a, asset in enumerate(assets):
        frames: list[tuple[Interval, BarFrame]] = []
        for base in INTRADAY_BASES:
            try:
                frames.append((base, service.history(asset.info, base).frame))
            except (DataUnavailableError, IntervalUnavailableError):  # a synthetic has no minutes
                continue
        for j, deposit in timed:
            assert deposit.at is not None  # noqa: S101 - filtered above
            instant = datetime.combine(deposit.day, deposit.at, zone)
            if asset.info.session_start is None:  # a cash session: the exchange's own date
                local = instant.astimezone(ZoneInfo(asset.info.timezone)).date()
                # After that day's close it waits for the next session's open.
                after = session_fraction(asset.info, local, instant) >= 1.0
                buy_days[j, a] = day_number(local) + after
            days = asset.data.days
            bar = int(np.searchsorted(days, int(buy_days[j, a]), side="left"))
            if bar >= len(days):
                continue  # no bar to buy on: run_market reports it
            bar_day = date(1970, 1, 1) + timedelta(days=int(days[bar]))
            session_t[j, a] = session_fraction(asset.info, bar_day, instant)
            stamp = instant.timestamp()
            for base, frame in frames:
                k = int(np.searchsorted(frame.time, stamp, side="right")) - 1
                if k >= 0 and stamp < frame.time[k] + base.seconds:
                    bar = (frame.open[k : k + 1], frame.high[k : k + 1], frame.low[k : k + 1])
                    at = np.array([(stamp - frame.time[k]) / base.seconds])
                    override[j, a] = fill_prices(
                        *bar, frame.close[k : k + 1], fill.mode, t=at, granularity=fill.granularity
                    )[0]
                    break
    return session_t, override, buy_days


def first_day(asset: LoadedAsset) -> date:
    return date(1970, 1, 1) + timedelta(days=int(asset.data.days[0]))


def last_day(asset: LoadedAsset) -> date:
    return date(1970, 1, 1) + timedelta(days=int(asset.data.days[-1]))
