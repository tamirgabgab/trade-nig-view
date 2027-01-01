"""``/api/ledger/tax-papers``, ``/advances`` and ``/advance-due`` (RM3, ADR 0225): Form 1325's rows
of the sales no Israeli tax was withheld from, the half-year's report with its advance, and the
half-years the user marked as reported (``app.ledger.advance``); and the year's income from abroad
in those accounts by Form 1324's lines (RM11, ADR 0247, ``app.ledger.form1324``).

Nothing is filed, sent or paid here, and the taxpayer's name and file number are never asked for.
Personal, as the ledger: no Claude tool reads these.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal, NamedTuple

from fastapi import APIRouter, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.ledger import LedgerNotFoundError, Store
from app.api.ledger_allocation import (
    Bars,
    Ground,
    Macro,
    Settings,
    Symbols,
    Today,
    account_terms,
    indexes,
    israel_today,
    taxed,
    withholding,
)
from app.api.ledger_performance import engine_accounts
from app.data.issuers import Country
from app.ledger import advance as adv
from app.ledger import bought_back as bb
from app.ledger import form1324, tax
from app.ledger.advance import HalfNo
from app.ledger.bought_back import AGORA
from app.models.settings import AppSettings
from app.planner.capital_gains import YearResults, settle
from app.storage.ledger import LedgerStore, TermsRow

router = APIRouter(prefix="/ledger", tags=["ledger"])

Year = Annotated[int, Path(ge=2006, le=2100)]
HalfPath = Annotated[int, Path(ge=1, le=2)]


class LedgerPaperRow(BaseModel):
    """A piece of a sale by Form 1325's columns, in shekels; null: not known."""

    account_id: int
    symbol: str
    name: str | None
    units: float
    buy_day: date
    cost: float | None = Field(description="With its commission (A)")
    rise: float | None = Field(description="One and the index's rise (B)")
    adjusted: float | None = Field(description="A times B (C)")
    day: date
    proceeds: float | None = Field(description="After the commission (D)")
    gain: float | None = Field(description="D less C, 0 at least")
    loss: float | None = Field(description="A less D, 0 at least, less the index's fall")
    at_risk: float = Field(description="Of the loss, what was bought again near the sale")


class LedgerPaperTable(BaseModel):
    """The sales of one form: a half-year, with the issuers in Israel or abroad."""

    half: HalfNo
    abroad: bool
    rows: list[LedgerPaperRow] = Field(description="By the sale's day")
    proceeds: float
    gain: float
    loss: float


class LedgerHalfYear(BaseModel):
    """The half-year's report: five amounts, and its date."""

    half: HalfNo
    end: date
    due: date = Field(description="By the Ordinance")
    report_by: date = Field(description="The last working day until it")
    days_left: int = Field(description="Until `report_by`; below 0: past")
    sales: int = Field(description="Rows of the form")
    proceeds: float
    gains: float
    losses: float = Field(description="As the year counts them")
    used: float = Field(description="The losses set against the gains")
    net: float
    advance: float
    with_approval: float = Field(
        description="What the losses of the accounts with tax withheld would take off the "
        "advance, with the assessing officer's approval"
    )
    reported: bool
    paid: float | None = Field(description="As the user typed it")


class LedgerPaperAccount(BaseModel):
    """A taxed account that sold in some year."""

    account_id: int
    withholds: bool
    assumed: bool = Field(description="By its currency: not set in Fees & tax")


class LedgerAbroadLine(BaseModel):
    """A line of Form 1324 for one country, in shekels."""

    income_field: int = Field(description="The income's field in the form for 2025")
    tax_field: int = Field(description="The field of the tax paid abroad")
    kind: Literal["dividends", "interest", "sales"]
    country: Country | None = Field(description="null: the ledger does not know it")
    symbols: list[str]
    gross: float = Field(description="Of sales, the total of their proceeds")
    set_off: float = Field(description="The year's loss set against it")
    income: float = Field(description="`gross` less `set_off`")
    withheld: float | None = Field(description="Tax withheld abroad; null: not in the ledger")


class LedgerAbroad(BaseModel):
    """The year's income from abroad in the accounts with no Israeli tax withheld."""

    lines: list[LedgerAbroadLine]
    income: float = Field(description="Without the sales, as the form's total")
    withheld: float


class LedgerTaxPapers(BaseModel):
    year: int
    years: list[int] = Field(
        description="The years with such sales or income, or a half-year marked, the one asked "
        "for and the one whose report is near"
    )
    rate_pct: float
    losses: adv.Losses
    carried_in: float = Field(description="The loss carried into the year")
    halves: list[LedgerHalfYear]
    tables: list[LedgerPaperTable]
    abroad: LedgerAbroad
    accounts: list[LedgerPaperAccount]
    notes: list[str] = Field(description="What to check in the rows")
    warnings: list[str]


class LedgerAdvanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paid: float | None = Field(default=None, ge=0, le=1e10, description="Shekels; null: not typed")


class LedgerAdvanceDue(BaseModel):
    """A half-year's report that is near, or late, and not marked as reported."""

    year: int
    half: HalfNo
    report_by: date
    days_left: int = Field(description="Until `report_by`; below 0: past")
    urgent: bool
    sales: int


def _names(symbols: set[str]) -> str:
    return ", ".join(sorted(symbols))


def _unused_loss(
    base: tax.Taxed, rows: list[tuple[bb.Row, tax.Sold]], accounts: set[int], half: adv.Half
) -> float:
    """What each of ``accounts`` had not set off itself from January to the end of ``half``."""
    total, first = 0.0, date(half.year, 1, 1)
    for a in accounts:
        year = YearResults()
        for r, (day, value, abroad) in rows:
            if r.piece.account_id == a and first <= day <= half.end and value is not None:
                year.add(value, abroad)
        paid = [d.paid for d in base.dividends if d.account_id == a and first <= d.day <= half.end]
        total += settle(year, 0.0, paid, base.dividend_rate, base.rules).left
    return total


def half_results(
    ground: Ground,
    withholds: Mapping[int, bool],
    year: int,
    more: Iterable[tuple[bb.Row, tax.Sold]] = (),
) -> list[adv.Results]:
    """The two half-years of ``year`` for the accounts with no tax withheld, ``more`` sold as
    well: each piece and what it is to the tax."""
    taxable = [r for r in ground.rows if not r.exempt]
    rows = [*zip(taxable, ground.recorded.sold, strict=True), *more]
    sold = [(d, v or 0.0) for r, (d, v, _) in rows if not withholds[r.piece.account_id]]
    others = {a for r, _ in rows if withholds[a := r.piece.account_id]}
    return [
        adv.Results(
            sum(max(v, 0.0) for day, v in sold if adv.half_of(day) == h),
            sum(max(-v, 0.0) for day, v in sold if adv.half_of(day) == h),
            _unused_loss(ground.base, rows, others, h),
        )
        for h in (adv.Half(year, 1), adv.Half(year, 2))
    ]


class _Line(NamedTuple):
    """A piece sold with no tax withheld."""

    row: adv.FormRow
    abroad: bool
    #: Its taxable shekels as the year counts them.
    value: float | None
    at_risk: float
    #: The part of ``at_risk`` that Settings > Tax does not count.
    dropped: float

    @property
    def half(self) -> adv.Half:
        return adv.half_of(self.row.piece.day)


def _notes(lines: list[_Line], base: tax.TaxBase) -> list[str]:
    """What to check in the rows of the year."""
    pieces = [x.row for x in lines]
    out: list[str] = []
    if unknown := {r.piece.symbol for r in pieces if r.gain is None}:
        out.append(f"No shekel cost or rate, so not in the amounts: {_names(unknown)}")
    if old := {r.piece.symbol for r in pieces if r.piece.buy_day < adv.OLD}:
        out.append(
            "Bought before 2006: another form or a part at 35% may apply, not computed here: "
            f"{_names(old)}"
        )
    if fell := {r.piece.symbol for r in pieces if r.fell}:
        out.append(
            "The exchange rate or the index fell, and by circular 10/2025 its fall is taken off "
            f"the loss, which is then less than the cost less the proceeds: {_names(fell)}"
        )
    if any(x.dropped >= AGORA for x in lines):
        out.append(
            "A loss that was bought again near its sale is in the table and not in the half-year's "
            "losses (Settings > Tax)"
        )
    if base == "nominal":
        out.append(
            "Always by the law, so not the same as the tax by year, which Settings > Tax counts "
            "nominal"
        )
    return out


KINDS: dict[form1324.Fields, Literal["dividends", "sales"]] = {
    form1324.DIVIDENDS: "dividends",
    form1324.SALES: "sales",
}


def _abroad(
    year: tax.TaxYear | None,
    ground: Ground,
    lines: list[_Line],
    withholds: dict[int, bool],
    settings: AppSettings,
) -> LedgerAbroad:
    """``year``'s income from abroad by the form's lines; ``lines`` the pieces sold in it."""
    base, own = ground.base, settings.portfolio
    found: list[form1324.Line] = []
    if year is not None:
        mine = [d for d in base.dividends if d.day.year == year.year]
        found = form1324.lines(
            [
                (d, spared)
                for d, spared in zip(mine, year.spared, strict=True)
                if d.issuer.abroad and not withholds[d.account_id]
            ],
            [i for i in base.interest if i.day.year == year.year and not withholds[i.account_id]],
            [
                (p.symbol, ground.known[p.symbol].issuer.country, x.row.proceeds)
                for x in lines
                if x.abroad and (p := x.row.piece) and x.row.proceeds is not None
            ],
            {"USD": own.interest_usd_tax_pct, "ILS": own.interest_ils_tax_pct},
        )
    income = [x for x in found if x.fields != form1324.SALES]
    return LedgerAbroad(
        lines=[
            LedgerAbroadLine(
                income_field=x.fields[0],
                tax_field=x.fields[1],
                kind=KINDS.get(x.fields, "interest"),
                country=x.country,
                symbols=sorted(x.symbols),
                gross=x.gross,
                set_off=x.set_off,
                income=x.income,
                withheld=x.withheld,
            )
            for x in found
        ],
        income=sum(x.income for x in income),
        withheld=sum(x.withheld or 0.0 for x in income),
    )


def _table(half: HalfNo, abroad: bool, lines: list[_Line], ground: Ground) -> LedgerPaperTable:
    return LedgerPaperTable(
        half=half,
        abroad=abroad,
        rows=[
            LedgerPaperRow(
                account_id=(p := x.row.piece).account_id,
                symbol=p.symbol,
                name=ground.known[p.symbol].name,
                units=p.units,
                buy_day=p.buy_day,
                cost=x.row.cost,
                rise=x.row.rise,
                adjusted=x.row.adjusted,
                day=p.day,
                proceeds=x.row.proceeds,
                gain=x.row.gain,
                loss=x.row.loss,
                at_risk=x.at_risk,
            )
            for x in lines
        ],
        proceeds=sum(x.row.proceeds or 0.0 for x in lines),
        gain=sum(x.row.gain or 0.0 for x in lines),
        loss=sum(x.row.loss or 0.0 for x in lines),
    )


@router.get("/tax-papers", response_model=LedgerTaxPapers)
def tax_papers(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    year: Annotated[
        int | None, Query(ge=1994, le=2100, description="Omitted: the one whose report is near")
    ] = None,
) -> LedgerTaxPapers:
    """The papers of one tax year (estimated: not a filing)."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    ix, warnings = indexes(macro, today.market, "law")
    ground = taxed(today, store, settings, ix)
    withholds, saved = today.withholds, store.terms()
    rows, counted = [r for r in ground.rows if not r.exempt], ground.recorded
    upcoming = adv.report_year(today.day, settings.portfolio.advance_remind_days)
    chosen = year or upcoming
    lines = [
        _Line(
            adv.form_row(r.piece, ix),
            r.abroad,
            value,
            (without or 0.0) - (whole or 0.0),
            (value or 0.0) - (whole or 0.0),
        )
        for r, (_, value, _), (_, whole, _), (_, without, _) in zip(
            rows, counted.sold, counted.whole, counted.without, strict=True
        )
        if not withholds[r.piece.account_id]
    ]
    marked = store.advances()
    # A marked half-year stays within reach when its sales are gone: its payment still counts.
    years = {x.half.year for x in lines} | {y for y, _ in marked} | {chosen, upcoming}
    earned = [*(d for d in ground.base.dividends if d.issuer.abroad), *ground.base.interest]
    years |= {x.day.year for x in earned if not withholds[x.account_id]}
    lines = sorted(
        (x for x in lines if x.half.year == chosen),
        key=lambda x: (x.row.piece.day, x.row.piece.symbol, x.row.piece.buy_day),
    )
    halves = [adv.Half(chosen, 1), adv.Half(chosen, 2)]
    sellers = {r.piece.account_id for r in rows}
    results = half_results(ground, withholds, chosen)
    base = ground.base
    of_year = next((y for y in base.years(chosen) if y.year == chosen), None)
    carried = 0.0 if of_year is None else of_year.carried_in
    how = settings.portfolio.advance_losses
    tables = [
        _table(h.half, abroad, of, ground)
        for h in halves
        for abroad in (True, False)
        if (of := [x for x in lines if x.half == h and x.abroad == abroad])
    ]
    rate = base.gains_rate
    return LedgerTaxPapers(
        year=chosen,
        years=sorted(years, reverse=True),
        rate_pct=settings.planner.gains_tax_pct,
        losses=how,
        carried_in=carried,
        halves=[
            LedgerHalfYear(
                half=h.half,
                end=h.end,
                due=h.due,
                report_by=h.report_by,
                days_left=(h.report_by - today.day).days,
                sales=sum(len(t.rows) for t in tables if t.half == h.half),
                proceeds=sum(t.proceeds for t in tables if t.half == h.half),
                gains=r.gains,
                losses=r.losses,
                used=a.used,
                net=a.net,
                advance=a.net * rate,
                with_approval=a.with_approval * rate,
                reported=(h.year, h.half) in marked,
                paid=marked.get((h.year, h.half)),
            )
            for h, r, a in zip(
                halves, results, adv.advances(results, carried, how, base.rules), strict=True
            )
        ],
        tables=tables,
        abroad=_abroad(of_year, ground, lines, withholds, settings),
        accounts=[
            LedgerPaperAccount(
                account_id=a,
                withholds=withholds[a],
                assumed=saved.get(a, TermsRow()).tax_withheld is None,
            )
            for a in sorted(sellers | {x.account_id for x in earned})
        ],
        notes=_notes(lines, settings.portfolio.tax_base),
        warnings=[*today.market.warnings, *warnings],  # not the values: no sale stands on one
    )


@router.put("/advances/{year}/{half}", status_code=HTTPStatus.NO_CONTENT)
def save_advance(year: Year, half: HalfPath, body: LedgerAdvanceIn, store: Store) -> Response:
    """Mark a half-year as reported, with the advance paid if it is given. Nothing is sent."""
    store.save_advance(year, half, body.paid)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/advances/{year}/{half}", status_code=HTTPStatus.NO_CONTENT)
def delete_advance(year: Year, half: HalfPath, store: Store) -> Response:
    if not store.delete_advance(year, half):
        raise LedgerNotFoundError(f"Half-year {half} of {year} is not marked as reported")
    return Response(status_code=HTTPStatus.NO_CONTENT)


def sales_not_withheld(store: LedgerStore, half: adv.Half) -> int:
    """The sales of ``half`` in taxed accounts with no tax withheld."""
    rows = store.accounts()
    terms, withholds = account_terms(store, rows), withholding(store, rows)
    accounts = {
        a.id
        for a in engine_accounts(store, rows).values()
        if not (a.model or terms[a.id].exempt or withholds[a.id])
    }
    return sum(
        t.kind == "sell" and t.account_id in accounts and half.start <= t.day <= half.end
        for t in store.transactions()
    )


@router.get("/advance-due", response_model=LedgerAdvanceDue | None)
def advance_due(store: Store, settings: Settings) -> LedgerAdvanceDue | None:
    """The report Today reminds of: near or late by Settings > Tax's days, not marked as reported,
    of a half-year with a sale in an account with no tax withheld. No amount."""
    day, marked = israel_today(), store.advances()
    for h in adv.reminders(day, settings.portfolio.advance_remind_days):
        sales = 0 if (h.year, h.half) in marked else sales_not_withheld(store, h)
        if sales:
            left = (h.report_by - day).days
            return LedgerAdvanceDue(
                year=h.year,
                half=h.half,
                report_by=h.report_by,
                days_left=left,
                urgent=left <= adv.URGENT_DAYS,
                sales=sales,
            )
    return None
