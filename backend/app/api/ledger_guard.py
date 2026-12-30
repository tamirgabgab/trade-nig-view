"""``/api/ledger`` - the real portfolio's risk (XY15, ADR 0194) and its guard (RM4, ADR 0228): the
rules with their state, the US assets against $60,000, the idle cash and the ledger's health
(``app.ledger.risk`` and ``guard``).

The daily check (``app.ledger.guard.GuardService``) writes to the notification centre, which no
Claude tool reads; its Telegram message, off at first, says only that a rule was crossed. Nothing
here advises a trade, writes one or is sent to a broker (CLAUDE.md §10).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import date
from typing import cast

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.ledger import Store, yahoo_splits
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, Today
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.ledger import allocation as alloc
from app.ledger import book, guard
from app.ledger import performance as perf
from app.ledger import risk as rk
from app.ledger import securities as secs
from app.ledger.book import Currency
from app.ledger.employer import Award
from app.macro.service import MacroService
from app.models.bars import Interval
from app.models.settings import GUARD_RULES, AppSettings, GuardRule, PortfolioSettings
from app.planner.deposits import EPOCH
from app.planner.rates_path import today_rate
from app.storage.ledger import LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerRiskLine(BaseModel):
    name: str
    value: float
    weight: float
    normal: float = Field(description="Its part of the Normal VaR (a fraction of the covered)")
    historical: float = Field(description="Its part of the FHS VaR")


class LedgerExcluded(BaseModel):
    name: str
    value: float
    reason: str


class LedgerCheck(BaseModel):
    """A rule: fractions, but the US assets in dollars."""

    rule: GuardRule
    name: str | None
    value: float | None
    threshold: float
    over: list[str]
    fired: bool
    speaks: bool = Field(description="It writes to the notification centre when crossed")
    told: date | None = Field(
        description="The last session whose check told of it, until it is back inside its band"
    )
    again_below: float = Field(description="It speaks again once a check found it below this")


class LedgerUsAsset(BaseModel):
    symbol: str
    name: str | None
    value: float = Field(description="Dollars")
    checked: bool = Field(description="The user confirmed its country; else the app's suggestion")


class LedgerUsAssets(BaseModel):
    """What the ledger holds in US securities, in dollars (RM4)."""

    lines: list[LedgerUsAsset]
    total: float
    limit: float
    cash: float = Field(description="Dollar cash at a US broker: not in the total")


class LedgerIdleCash(BaseModel):
    """The cash of the accounts of securities, in shekels (RM4)."""

    ils: float
    usd: float = Field(description="The dollar cash, in shekels")
    weight: float = Field(description="A fraction of the portfolio")
    rate: float | None = Field(description="The Bank of Israel's rate a year (a fraction)")
    earns: float | None = Field(
        description="A year of the shekel cash at that rate, before tax, in shekels"
    )


class LedgerRisk(BaseModel):
    level: float
    covered: float = Field(description="Shekels measured (riskless cash included)")
    riskless: float
    periods: int
    start: date | None
    end: date | None
    var_normal: float | None
    es_normal: float | None
    var_historical: float | None
    es_historical: float | None
    lines: list[LedgerRiskLine]
    excluded: list[LedgerExcluded]
    checks: list[LedgerCheck]
    checked: date | None = Field(description="The last session the daily check read")
    us_assets: LedgerUsAssets | None = Field(description="Null with no dollar rate")
    idle_cash: LedgerIdleCash
    note: str | None
    warnings: list[str]


class LedgerIssue(BaseModel):
    kind: guard.IssueKind
    account_id: int | None
    symbol: str | None
    currency: Currency | None
    day: date | None = Field(description="The last price's or balance's, or the split's")
    ratio: float | None


class LedgerHealth(BaseModel):
    issues: list[LedgerIssue]
    checked: date | None = Field(description="The last session the daily check read")


class LedgerGuardChecked(BaseModel):
    messages: int = Field(description="Written to the notification centre")


def _limits(s: PortfolioSettings) -> dict[GuardRule, tuple[float, float]]:
    """Each rule's limit and its band, at most half the limit: a number that cannot be below 0
    must be able to get back under it."""
    percent: dict[GuardRule, float] = {
        "holding": s.warn_holding_pct,
        "currency": s.warn_currency_pct,
        "sector": s.warn_sector_pct,
        "var_share": s.warn_var_share_pct,
        "top5": s.warn_top5_pct,
        "drift": s.warn_drift_pct,
    }
    return {
        **{rule: (p / 100, min(s.guard_band_pct, p / 2) / 100) for rule, p in percent.items()},
        "us_assets": (guard.US_LIMIT, guard.US_BAND),
        "health": (0.0, 0.0),
    }


def _risk(today: Today, settings: AppSettings) -> rk.PortfolioRisk:
    """By the closes up to its day: the daily check may read a session late (RM11)."""
    q, last = settings.quant, today.day.toordinal()

    def by_then(p: perf.Prices | None) -> perf.Prices | None:
        n = 0 if p is None else p.at(last) + 1
        return replace(p, days=p.days[:n], close=p.close[:n], adj=p.adj[:n]) if p and n else None

    return rk.risk(
        today.lines,
        lambda symbol: by_then(today.market.price_of(symbol)),
        by_then(today.market.dollar()),
        settings.portfolio.var_level_pct / 100,
        q.cov_window,
        q.cov_estimator,
        q.ewma_lambda,
    )


def _drift(today: Today, store: LedgerStore) -> dict[str, float]:
    """Each group's distance from its target in the active dimension (none without targets)."""
    active = next(((d, t) for d, t in store.targets().items() if t.active), None)
    if active is None or not today.lines:
        return {}
    targets = {name: w / 100 for name, w in active[1].weights.items()}
    groups = alloc.table(today.lines, cast("alloc.Dimension", active[0]), targets)
    return {g.name: abs(g.drift or 0.0) for g in groups}


def _us_assets(today: Today, store: LedgerStore) -> guard.UsAssets | None:
    """None with no dollar rate."""
    if not today.market.known:
        return None
    known = secs.securities(today.txns, store.issuers(), today.universe.resolve)
    brokers = {a for a, t in store.terms().items() if t.us_broker}
    return guard.us_assets(today.lines, known, brokers, today.rate)


def _numbers(
    today: Today, store: LedgerStore, got: rk.PortfolioRisk, us: guard.UsAssets | None
) -> dict[GuardRule, dict[str, float] | None]:
    """Every rule's items but the ledger's health."""
    return {
        **rk.weights(today.lines, got),
        "drift": _drift(today, store),
        "us_assets": None if us is None else {"": us.total},
    }


def _health(
    today: Today, splits: guard.Splits, typed_days: int, awards: Sequence[Award]
) -> list[guard.Issue]:
    issues = guard.health(
        perf.accounts_of(today.accounts, None),
        today.txns,
        book.run(today.txns, today.market.rate),
        today.market.price_of,
        splits,
        typed_days,
        today.day,
    )
    return [*issues, *guard.award_splits(awards, splits, today.day)]


def _state(request: Request) -> guard.State:
    return cast("guard.GuardService", request.app.state.guard).state()


@router.get("/risk", response_model=LedgerRisk)
def portfolio_risk(
    request: Request,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerRisk:
    """VaR and ES of today's positions in shekels, each holding's part, the rules against their
    thresholds, the US assets and the idle cash."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    got, us, state = _risk(today, settings), _us_assets(today, store), _state(request)
    limits, values = _limits(settings.portfolio), _numbers(today, store, got, us)
    checks: list[LedgerCheck] = []
    for rule, items in values.items():
        limit, band = limits[rule]
        c = rk.check(rule, items, limit)
        checks.append(
            LedgerCheck(
                **asdict(c),
                fired=c.fired,
                speaks=rule in settings.portfolio.guard_rules,
                told=max(state.told.get(rule, {}).values(), default=None),
                again_below=limit - band,
            )
        )
    return LedgerRisk(
        level=got.level,
        covered=got.covered,
        riskless=got.riskless,
        periods=got.periods,
        start=got.start,
        end=got.end,
        var_normal=got.var_normal,
        es_normal=got.es_normal,
        var_historical=got.var_historical,
        es_historical=got.es_historical,
        lines=[LedgerRiskLine(**asdict(x)) for x in got.lines],
        excluded=[LedgerExcluded(name=n, value=v, reason=r) for n, v, r in got.excluded],
        checks=checks,
        checked=state.checked,
        us_assets=None if us is None else LedgerUsAssets(**asdict(us), limit=guard.US_LIMIT),
        idle_cash=_idle_cash(today, macro),
        note=got.note,
        warnings=today.warnings,
    )


def _idle_cash(today: Today, macro: MacroService) -> LedgerIdleCash:
    traded = {t.account_id for t in today.txns if t.kind in book.TRADES}
    held = {a for a in today.tradable if today.accounts[a].kind != "cash" or a in traded}
    lines, cash = today.lines, [p for p in today.lines if p.cash and p.account_id in held]
    ils = sum(p.value for p in cash if p.currency == "ILS")
    usd = sum(p.value for p in cash if p.currency == "USD")
    total = sum(p.value for p in lines)
    try:
        rate = today_rate(macro)
    except DataUnavailableError:
        rate = None
    return LedgerIdleCash(
        ils=ils,
        usd=usd,
        weight=(ils + usd) / total if total > perf.EMPTY else 0.0,
        rate=rate,
        earns=None if rate is None else ils * rate,
    )


@router.get("/health", response_model=LedgerHealth)
def ledger_health(
    request: Request,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerHealth:
    """What in the ledger makes its numbers wrong today; the splits are Yahoo's as the last daily
    check read them (nothing is read from Yahoo here)."""
    state = _state(request)
    today = Today(store, universe, service, macro)
    issues = _health(today, state.splits, settings.portfolio.typed_days, store.awards())
    return LedgerHealth(issues=[LedgerIssue(**asdict(i)) for i in issues], checked=state.checked)


@router.post("/guard/check", response_model=LedgerGuardChecked)
def check_now(request: Request) -> LedgerGuardChecked:
    """The daily check now, by the last New York session's closes."""
    service = cast("guard.GuardService", request.app.state.guard)
    return LedgerGuardChecked(messages=service.step(now=True))


# The daily check's two readers (``GuardService``)


def refresh(
    store: LedgerStore, universe: Universe, service: BarService, session: date, since: float
) -> bool:
    """Refresh the daily bars of what the real accounts hold, fetched before ``since``; whether
    every one of New York's has the ``session``'s."""
    ready = True
    real = {a.id for a in store.accounts() if a.kind != "model"}
    txns = [t for t in store.transactions() if t.account_id in real]
    for symbol in {s for _, s in book.run(txns, lambda _: None).holdings}:
        info = universe.resolve(symbol)
        if info is None:
            continue
        try:
            time = service.history(info, Interval.D1, fresh_after=since).frame.time
        except DataUnavailableError:
            ready = False
            continue
        last = EPOCH.toordinal() + int(time[-1]) // 86400 if len(time) else 0
        ready = ready and (calendar_for(info) != "nyse" or last >= session.toordinal())
    return ready


def read(
    store: LedgerStore,
    universe: Universe,
    service: BarService,
    macro: MacroService,
    settings: AppSettings,
    session: date,
    splits: guard.Splits,
) -> guard.Reading | None:
    """The rules on ``session`` by its closes, and the ledger's health now, as the page lists it (a
    price typed today counts); None with an empty ledger. A symbol whose splits Yahoo did not give
    now keeps the ones of the last check (``splits``), which the employer's shares are warned by
    too."""
    today, awards = Today(store, universe, service, macro, session), store.awards()
    if not today.txns and not awards:
        return None
    s, now = settings.portfolio, Today(store, universe, service, macro)
    fresh, _ = yahoo_splits(universe, service, now.txns, awards)
    splits = {**splits, **fresh}
    issues = _health(now, splits, s.typed_days, awards)
    health = dict.fromkeys((i.key for i in issues), 1.0)
    told = {i.key: guard.issue_text(i, now.names) for i in issues}
    speaks: list[GuardRule] = [r for r in GUARD_RULES if r in s.guard_rules]
    if not today.txns:  # the employer's shares alone: no other rule has a number
        only: list[GuardRule] = [r for r in speaks if r == "health"]
        return guard.Reading({"health": health}, _limits(s), only, told, splits)
    values = _numbers(today, store, _risk(today, settings), _us_assets(today, store))
    dollars = any("USD" in dict(p.groups["currency"]) for p in today.lines)
    if dollars and not today.market.known:  # a dollar counted as a shekel: what was told of stays
        values = dict.fromkeys(values)
    five = values["top5"]
    return guard.Reading(
        values={
            **values,
            # One item, whichever they are.
            "top5": None if five is None else dict(zip([""], five.values(), strict=False)),
            "health": health,
        },
        limits=_limits(s),
        speaks=speaks,
        issues=told,
        splits=splits,
    )
