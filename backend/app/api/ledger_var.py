"""``/api/ledger/var`` - the real portfolio's VaR a week and a month ahead, and the day's, the
week's and the month's tested on the past (RM6, ADR 0236, ``app.ledger.tail``).

No Claude tool reads this: the day's number is ``/ledger/risk``'s. Nothing here advises a trade or
is sent to a broker (CLAUDE.md §10).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import Store
from app.api.ledger_allocation import Bars, Macro, Symbols, Today
from app.api.ledger_guard import Settings
from app.api.ledger_stress import portfolio_of, saved_stand_ins
from app.indicators.residual_mr import MARKET
from app.ledger import performance as perf
from app.ledger import stress, tail
from app.ledger.allocation import Position

router = APIRouter(prefix="/ledger", tags=["ledger"])

#: The trading days of the shorter test.
RECENT = 1000


class LedgerVarAhead(BaseModel):
    """A period's VaR and ES today, fractions of ``covered``."""

    ahead: tail.Ahead
    covered: float = Field(description="Shekels measured (riskless cash included)")
    var_normal: float
    es_normal: float
    var_historical: float
    es_historical: float
    periods: int = Field(description="The overlapping periods it is read from")
    start: date
    stood_in: float = Field(description="Shekels whose window leans on a stand-in's prices")


class LedgerVarTested(BaseModel):
    method: tail.Method
    periods: int
    broken: int
    expected: float
    kupiec: float | None = Field(description="p: as many as the level says")
    christoffersen: float | None = Field(description="p: they do not come together")
    z2: float | None = Field(description="Acerbi-Szekely's: below 0, deeper than the ES")
    z2_p: float | None
    verdict: tail.Verdict = Field(description="By Kupiec's: the VaR is too `low` or too `high`")
    together: bool = Field(description="Christoffersen's fails: the breaks come together")
    deep: bool = Field(description="Acerbi-Szekely's fails: the ES is too low")


class LedgerVarWalked(BaseModel):
    ahead: tail.Ahead
    start: date
    end: date
    measured: float = Field(description="The share of the portfolio measured, on average")
    stood_in: float = Field(description="Of it, what a stand-in moved")
    tested: list[LedgerVarTested]


class LedgerVar(BaseModel):
    level: float
    ahead: list[LedgerVarAhead] = Field(description="A week and a month; none: too short a past")
    missing: list[str] = Field(description="Held today and not in them")
    today: list[LedgerVarWalked] = Field(description="Today's holdings on the past")
    was: list[LedgerVarWalked] = Field(description="The portfolio as it was")
    warnings: list[str]


def _number(v: float) -> float | None:
    return v if math.isfinite(v) else None


def _walked(w: tail.Walked) -> LedgerVarWalked:
    return LedgerVarWalked(
        ahead=w.ahead,
        start=w.start,
        end=w.end,
        measured=w.measured,
        stood_in=w.stood_in,
        tested=[
            LedgerVarTested.model_validate(
                {k: _number(v) if isinstance(v, float) else v for k, v in asdict(t).items()}
            )
            for t in w.tested
        ],
    )


@router.get("/var", response_model=LedgerVar)
def portfolio_var(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    past: Annotated[
        Literal["long", "recent"],
        Query(description="Today's holdings since 2000, or the last 1,000 days of own prices"),
    ] = "long",
) -> LedgerVar:
    """The VaR and ES of a week and a month, and the three horizons' tested on the past: today's
    holdings, and the portfolio as it was."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    q, level = settings.quant, settings.portfolio.var_level_pct / 100
    model = tail.Model(level, q.cov_window, q.cov_estimator, q.ewma_lambda)
    saved, price_of, fx = saved_stand_ins(store), today.market.price_of, today.market.dollar()

    def build(lines: Sequence[Position]) -> stress.Portfolio:
        return portfolio_of(lines, today, saved)

    p = build(today.lines)
    paths, held = tail.paths(p, price_of, fx), tail.today(p)
    ahead: list[LedgerVarAhead] = []
    missing = {name for name, _, _ in p.excluded}
    for name in tail.PERIODS:
        found = tail.Walk(paths, held, name, model, real=False).last()
        if found is None:
            continue
        live, got = found
        missing |= {c.name for j, c in enumerate(p.columns) if j not in live}
        ahead.append(
            LedgerVarAhead(
                ahead=name,
                covered=got.covered,
                var_normal=got.var[0],
                es_normal=got.es[0],
                var_historical=got.var[1],
                es_historical=got.es[1],
                periods=got.periods,
                start=date.fromordinal(int(p.grid[got.first])),
                stood_in=sum(p.columns[j].value for j in live if paths.own[j] > got.first),
            )
        )
    begin = _begin(p, price_of(MARKET) if past == "recent" else None)
    was: list[LedgerVarWalked] = []
    if today.txns:
        series = tail.lines(
            perf.accounts_of(today.accounts, None),
            today.txns,
            today.days,
            price_of,
            today.market.x,
            today.classify,
        )
        old, then = tail.held(series, today.days[0], price_of, build)
        # The day of the first transaction: the one before it has nothing yet.
        first = int(np.searchsorted(old.grid, today.days[1].toordinal()))
        was = _walks(tail.paths(old, price_of, fx), then, model, real=True, begin=first)
    return LedgerVar(
        level=level,
        ahead=ahead,
        missing=sorted(missing),
        today=[]
        if begin is None
        else _walks(paths, held, model, real=past == "recent", begin=begin),
        was=was,
        warnings=today.warnings,
    )


def _begin(p: stress.Portfolio, recent: perf.Prices | None) -> int | None:
    """The first close tested: since 2000, or ``recent``'s :data:`RECENT` days ago."""
    since = stress.since(p)
    if since is None:
        return None
    day = since.toordinal()
    if recent is not None:
        day = max(day, int(recent.days[-RECENT - 1 :][0]))
    return int(np.searchsorted(p.grid, day))


def _walks(
    p: tail.Paths, held: tail.Held, model: tail.Model, *, real: bool, begin: int
) -> list[LedgerVarWalked]:
    every: tuple[tail.Ahead, ...] = ("day", "week", "month")
    got = [tail.walk(p, held, a, model, real=real, begin=begin) for a in every]
    return [_walked(w) for w in got if w is not None]
