"""``/api/ledger/stress`` and ``/stand-ins`` - what a crisis would do to the real portfolio (RM5,
ADR 0232): past episodes and shocks on today's holdings, and what hedging the dollar would do
(``app.ledger.stress``); and the likeliest way to lose a typed amount (RM6, ADR 0236,
``app.ledger.reverse``).

No Claude tool reads this. Nothing here advises a trade, writes one or is sent to a broker
(CLAUDE.md §10): the only thing written is which security stands for a holding before it had
prices.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import Bars, Macro, Symbols, Today
from app.api.ledger_employer import shares
from app.api.ledger_guard import LedgerExcluded
from app.api.ledger_performance import Symbol
from app.ledger import reverse, stress
from app.ledger.allocation import Position
from app.ledger.book import Currency
from app.models.synthetic import is_pair
from app.storage.ledger import LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerStandInIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    how: stress.How = Field(
        description="asis: its own moves, with the dollar's; hedged: with no dollar in them; "
        "beta: at the holding's beta to it"
    )


class LedgerPathPart(BaseModel):
    """Whose prices a holding's path takes, and when."""

    symbol: str
    how: stress.How | None = Field(description="Null: the holding's own")
    beta: float | None
    first: date
    last: date


class LedgerStressHolding(BaseModel):
    symbol: str
    name: str | None
    value: float
    parts: list[LedgerPathPart] = Field(description="The latest first; none: left out")
    chosen: LedgerStandInIn | None = Field(description="The user's stand-in")
    suggested: LedgerStandInIn | None


class LedgerStressLine(BaseModel):
    name: str
    value: float
    change: float
    stand_ins: list[LedgerPathPart] = Field(description="What stood for it in the window")


class LedgerPlayed(BaseModel):
    covered: float = Field(description="Shekels measured: the fractions are of it")
    change: float = Field(description="At the window's end")
    low: float = Field(description="The deepest fall from the highest value before it")
    low_day: date
    stood_in: float = Field(description="Shekels that leaned on a stand-in")
    lines: list[LedgerStressLine]
    missing: list[str] = Field(description="Held today, with no price then")


class LedgerEpisode(BaseModel):
    id: str
    name: str
    start: date
    end: date
    played: LedgerPlayed | None = Field(
        description="Null: under half of the securities have prices then"
    )


class LedgerShock(BaseModel):
    """A month: fractions of the shekels measured."""

    covered: float
    spy: float = Field(description="As shocked, or as it follows the dollar")
    dollar: float = Field(description="As shocked, or as it follows SPY")
    change: float
    lines: list[LedgerStressLine]


class LedgerHedge(BaseModel):
    """Yearly volatility in shekels by the share of the dollars hedged."""

    name: str
    value: float
    dollars: float = Field(description="The share that carries the dollar's move")
    none: float
    full: float
    best: float = Field(description="The share hedged that makes it least, 0 to 1")
    least: float
    dollar_share: float = Field(description="The dollar's part of the variance")


class LedgerMove(BaseModel):
    spy: float = Field(description="In dollars")
    dollar: float = Field(description="In shekels")


class LedgerHappened(BaseModel):
    """Today's holdings through every period of the length since a day."""

    since: date
    starts: int
    share: float = Field(description="Of the starts, those that lost as much or more")
    times: int = Field(description="Such periods that do not overlap")
    worst: float
    worst_end: date


class LedgerReverse(BaseModel):
    covered: float
    loss: float = Field(description="A fraction of `covered`")
    months: int = Field(description="The overlapping months it is read from")
    chance: float = Field(description="Of losing as much or more, by a Normal law")
    deviations: float
    likeliest: LedgerMove
    lines: list[LedgerStressLine] = Field(description="Each holding in the likeliest scenario")
    spy_alone: float | None = Field(description="With the dollar where it is; null: no move does")
    dollar_alone: float | None = Field(description="With SPY where it is; null: no move does")
    happened: LedgerHappened | None


class LedgerStress(BaseModel):
    total: float
    starts: date | None = Field(description="From here an episode can be computed")
    episodes: list[LedgerEpisode]
    period: LedgerEpisode | None
    shock: LedgerShock | None
    worst: LedgerShock | None = Field(
        description="The same by SPY's worst fifth of months; when SPY is shocked down"
    )
    reverse: LedgerReverse | None
    reverse_note: str | None = Field(description="Why it is null")
    hedge: LedgerHedge | None
    hedges: list[LedgerHedge]
    months: int = Field(description="The overlapping months the hedge is read from")
    holdings: list[LedgerStressHolding]
    excluded: list[LedgerExcluded]
    warnings: list[str]


def path_part(p: stress.Part) -> LedgerPathPart:
    return LedgerPathPart(**asdict(p))


def _line(x: stress.Line) -> LedgerStressLine:
    return LedgerStressLine(
        name=x.name, value=x.value, change=x.change, stand_ins=[path_part(p) for p in x.stand_ins]
    )


def _episode(p: stress.Portfolio, ident: str, name: str, start: date, end: date) -> LedgerEpisode:
    got = stress.play(p, start, end)
    return LedgerEpisode(
        id=ident,
        name=name,
        start=start,
        end=end,
        played=None
        if got is None
        else LedgerPlayed(
            covered=got.covered,
            change=got.change,
            low=got.low,
            low_day=got.low_day,
            stood_in=got.stood_in,
            lines=[_line(x) for x in got.lines],
            missing=got.missing,
        ),
    )


def _shock(got: stress.Shocked | None) -> LedgerShock | None:
    return None if got is None else LedgerShock.model_validate(asdict(got))


def _stand_in(s: stress.StandIn | None) -> LedgerStandInIn | None:
    return None if s is None else LedgerStandInIn(symbol=s.symbol, how=s.how)


def _reverse(got: reverse.Reverse) -> LedgerReverse:
    return LedgerReverse(
        **{k: v for k, v in asdict(got).items() if k != "lines"},
        lines=[_line(x) for x in got.lines],
    )


#: Each length's weekdays.
OVER = {"month": stress.MONTH, "quarter": 3 * stress.MONTH, "year": stress.YEAR}


def saved_stand_ins(store: LedgerStore) -> dict[str, stress.StandIn]:
    return {
        s: stress.StandIn(other, cast("stress.How", how))
        for s, (other, how) in store.stand_ins().items()
    }


def portfolio_of(
    lines: Sequence[Position], today: Today, saved: Mapping[str, stress.StandIn]
) -> stress.Portfolio:
    """The paths of ``lines`` up to today."""
    resolve = today.universe.resolve
    infos = {x.symbol: resolve(x.symbol) for x in lines if x.symbol is not None}
    return stress.portfolio(
        lines,
        today.market.price_of,
        today.market.dollar(),
        stress.chains(saved, resolve),
        today.day,
        {s for s, info in infos.items() if info is not None and info.type == "stock"},
    )


Percent = Annotated[float | None, Query(gt=-100, le=1000)]


@router.get("/stress", response_model=LedgerStress)
def portfolio_stress(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    spy_pct: Percent = None,
    usd_pct: Percent = None,
    together: Annotated[bool, Query(description="The factor not shocked follows the other")] = True,
    start: Annotated[date | None, Query()] = None,
    end: Annotated[date | None, Query()] = None,
    loss: Annotated[float, Query(gt=0, description="To reverse from")] = 20,
    loss_unit: Literal["percent", "ils"] = "percent",
    over: Literal["month", "quarter", "year"] = "year",
    employer: Annotated[
        bool, Query(description="With the employer's vested shares, before their tax (RM10)")
    ] = False,
) -> LedgerStress:
    """Today's holdings through past episodes (and a period from ``start`` to ``end``), a month's
    shock of SPY, the dollar or both, the likeliest way to lose ``loss`` over ``over``, and the
    hedge of least variance."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    if (start is None) != (end is None):
        raise LedgerRefusedError("A period needs both its days")
    if start is not None and end is not None and not start < end <= today.day:
        raise LedgerRefusedError("A period ends after it starts, and not after today")
    saved = saved_stand_ins(store)
    lines, warnings = today.lines, today.warnings
    if employer:
        mine = shares(store, today)
        lines = [*lines, *mine.vested_lines]
        warnings = list(dict.fromkeys([*mine.warnings, *warnings]))
    held: dict[str, tuple[float, Currency]] = {}
    for line in lines:
        if line.symbol is not None:
            currency = stress.currency_of(line, today.market.price_of)
            value, _ = held.get(line.symbol, (0.0, currency))
            held[line.symbol] = (value + line.value, currency)
    p = portfolio_of(lines, today, saved)
    spy, usd = (None if v is None else v / 100 for v in (spy_pct, usd_pct))
    shekels = loss_unit == "ils"
    back = reverse.reverse(p, loss if shekels else loss / 100, OVER[over], shekels=shekels)
    whole, each, months = stress.hedges(p)
    parts = {c.name: c.parts for c in p.columns}
    holdings: list[LedgerStressHolding] = []
    for symbol, (value, currency) in sorted(held.items(), key=lambda x: -x[1][0]):
        info = universe.resolve(symbol)
        rest = stress.suggestions(symbol, info, currency)
        holdings.append(
            LedgerStressHolding(
                symbol=symbol,
                name=None if info is None else info.name,
                value=value,
                parts=[path_part(x) for x in parts.get(symbol, ())],
                chosen=_stand_in(saved.get(symbol)),
                suggested=_stand_in(rest[0] if rest else None),
            )
        )
    return LedgerStress(
        total=sum(x.value for x in lines),
        starts=stress.starts(p),
        episodes=[
            _episode(p, c.id, f"{c.name} ({c.region})", *stress.bounds(c.start, c.months))
            for c in stress.EPISODES
        ],
        period=None
        if start is None or end is None
        else _episode(p, "mine", "Your period", start, end),
        shock=_shock(stress.shock(p, spy, usd, together=together)),
        worst=_shock(stress.shock(p, spy, usd, together=together, worst=True))
        if spy is not None and spy < 0
        else None,
        reverse=None if isinstance(back, str) else _reverse(back),
        reverse_note=back if isinstance(back, str) else None,
        hedge=None if whole is None else LedgerHedge(**asdict(whole)),
        hedges=[LedgerHedge(**asdict(h)) for h in each],
        months=months,
        holdings=holdings,
        excluded=[LedgerExcluded(name=n, value=v, reason=r) for n, v, r in p.excluded],
        warnings=warnings,
    )


@router.put("/stand-ins/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def save_stand_in(
    symbol: Symbol,
    body: LedgerStandInIn,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
) -> Response:
    """What stands for a holding before it had prices, instead of the suggestion."""
    holding, info = symbol.strip().upper(), universe.resolve(body.symbol.strip())
    if info is None or is_pair(info):
        raise LedgerRefusedError(f"{body.symbol} is not a symbol of ChartLab: add it first")
    if info.symbol == holding:
        raise LedgerRefusedError("A holding cannot stand for itself")
    today = Today(store, universe, service, macro)
    stand_in = stress.StandIn(info.symbol, body.how)
    problem = stress.problem(today.market.price_of, holding, stand_in, today.day)
    if problem is not None:
        raise LedgerRefusedError(problem)
    store.save_stand_in(holding, info.symbol, body.how)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/stand-ins/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def delete_stand_in(symbol: Symbol, store: Store) -> Response:
    """Back to the suggestion."""
    if not store.delete_stand_in(symbol.strip().upper()):
        raise LedgerNotFoundError(f"No stand-in of your own for {symbol}")
    return Response(status_code=HTTPStatus.NO_CONTENT)
