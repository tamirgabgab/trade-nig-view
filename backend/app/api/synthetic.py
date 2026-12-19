"""``/api/synthetic`` - the user's synthetic symbols (Phase K, ADR 0031).

A definition is edited in place (``PUT`` with its revision); before an edit or a delete the page
shows what points at the symbol (``GET …/references``). Deleting removes the symbol from every
saved watchlist and deletes its drawings first, then the definition; layouts and Planner scenarios
keep their text (a layout then opens on the default symbol, a scenario reports the symbol missing).
"""

from __future__ import annotations

import datetime as dt
from contextlib import suppress
from dataclasses import asdict
from http import HTTPStatus
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import BaseModel, Field

from app.api.deps import (
    get_bar_service,
    get_drawings,
    get_layouts,
    get_scenarios,
    get_synthetic,
    get_universe,
    get_watchlists,
)
from app.data.adjust import dividend_adjust
from app.data.bar_service import BarService
from app.data.synthetic_fit import fit
from app.data.synthetic_returns import preview
from app.data.synthetic_shuffle import (
    chart_points,
    copy_decimals,
    measures,
    resampled,
    source_slice,
)
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import MINUS
from app.errors import ChartLabError, RevisionConflictError
from app.models.bars import BarFrame, date_to_ts, ts_to_date
from app.models.symbols import SymbolInfo
from app.models.synthetic import (
    FIRST_DAY,
    RATIO_DECIMALS,
    Distribution,
    DwellingDefinition,
    PairDefinition,
    Resampling,
    ReturnShape,
    ShuffleDefinition,
    SyntheticDefinition,
    is_synthetic,
)
from app.storage.documents import Document, DocumentStore
from app.storage.drawings import DrawingsRepository
from app.storage.synthetic import SyntheticNotFoundError, SyntheticSymbols

router = APIRouter(tags=["synthetic"])

SymbolPath = Annotated[
    str, Path(min_length=5, max_length=20, description="The symbol, e.g. 'SYN:WALK1'")
]
_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere: reload (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No synthetic symbol with this name (problem+json)"}
}


class InvalidSyntheticError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_synthetic"


class SyntheticOut(BaseModel):
    symbol: str
    revision: int
    last_date: dt.date | None = Field(
        description="The date of the last daily bar; null for a dwelling symbol or a pair (their"
        " data sets it)"
    )
    definition: SyntheticDefinition


class SyntheticUpdate(BaseModel):
    """``PUT`` body: the definition and the revision it was based on (0 creates)."""

    revision: int = Field(ge=0)
    definition: SyntheticDefinition


class SyntheticReferences(BaseModel):
    """What points at a symbol (shown before it is edited or deleted)."""

    layouts: list[str] = Field(description="Saved layouts charting it")
    compared_in: list[str] = Field(description="Saved layouts comparing it")
    watchlists: list[str]
    drawings: int = Field(description="Its number of drawings")
    scenarios: list[str] = Field(description="Saved Planner scenarios that mention it")


def _out(revision: int, definition: SyntheticDefinition) -> SyntheticOut:
    dated = not isinstance(definition, DwellingDefinition | PairDefinition)
    last = definition.last_date if dated else None
    return SyntheticOut(
        symbol=definition.symbol, revision=revision, last_date=last, definition=definition
    )


def _found(store: SyntheticSymbols, symbol: str) -> tuple[int, SyntheticDefinition]:
    found = store.get(symbol)
    if found is None:
        raise SyntheticNotFoundError(f"No synthetic symbol {symbol!r}")
    return found


def _mentions(value: object, symbol: str) -> bool:
    """Whether ``symbol`` appears as a whole string anywhere in a JSON document."""
    if isinstance(value, str):
        return value.upper() == symbol
    if isinstance(value, dict):
        value = list(cast("dict[str, object]", value).values())
    if isinstance(value, list):
        return any(_mentions(v, symbol) for v in cast("list[object]", value))
    return False


def _without(document: Document, symbol: str) -> Document | None:
    """The watchlist ``document`` without ``symbol``, or None when it does not hold it."""
    sections = cast("list[dict[str, Any]]", document["sections"])
    if not any(symbol in section["symbols"] for section in sections):
        return None
    return {
        **document,
        "sections": [
            {**section, "symbols": [s for s in section["symbols"] if s != symbol]}
            for section in sections
        ],
    }


class PreviewRequest(ReturnShape):
    """A parametric symbol's statistics, its seed and its length (no name needed)."""

    seed: Annotated[int, Field(ge=0, le=1_000_000)]
    bars: Annotated[int, Field(ge=100, le=10_000)] = 2500


class PreviewOut(BaseModel):
    """What a parametric symbol draws: its daily returns as a histogram (``edges``, ``counts``),
    the family's density as expected counts per bin at ``curve_x``, the realized yearly mean and
    volatility (%), skewness and excess kurtosis, the family's own (null: no finite value), and
    the days the floor of -99% caught."""

    edges: list[float]
    counts: list[int]
    curve_x: list[float]
    curve_counts: list[float]
    mean_pct: float
    vol_pct: float
    skewness: float
    excess_kurtosis: float
    family_skewness: float | None
    family_excess_kurtosis: float | None
    floored: int


@router.post("/synthetic/preview", response_model=PreviewOut)
def preview_synthetic(body: PreviewRequest) -> PreviewOut:
    """The returns a parametric symbol with these statistics draws (the dialog's preview)."""
    return PreviewOut.model_validate(asdict(preview(body, body.bars - 1, body.seed)))


class ShufflePreviewRequest(Resampling):
    """A copy's source, range (null: the source's whole history from 1970 to its last bar before
    today), draw (``Resampling``) and seed."""

    source: Annotated[str, Field(min_length=1, max_length=20)]
    start: Annotated[dt.date | None, Field(ge=FIRST_DAY)] = None
    end: dt.date | None = None
    seed: Annotated[int, Field(ge=0, le=1_000_000)]


class SequenceOut(BaseModel):
    """A path's sequence measures (``app.data.synthetic_shuffle.Measures``), in %."""

    total_return_pct: float
    max_drawdown_pct: float
    worst_year: int
    worst_year_pct: float
    longest_losing_streak: int


class ShufflePreviewOut(BaseModel):
    """The range used, its bars, units (days, weeks or months) and blocks of them, the days a
    rescale's floor caught, the closes of the source and of the copy at up to 400 dates (the first
    and the last among them), and both paths' sequence measures."""

    start: dt.date
    end: dt.date
    bars: int
    units: int
    blocks: int
    floored: int
    dates: list[dt.date]
    source_close: list[float]
    copy_close: list[float]
    source_measures: SequenceOut
    copy_measures: SequenceOut


def _market_daily(source: str, universe: Universe, bars: BarService) -> tuple[SymbolInfo, BarFrame]:
    """A market symbol's dividend-adjusted daily bars, or a 422 for anything else."""
    info = universe.resolve(source)
    if info is None or is_synthetic(info):
        raise InvalidSyntheticError(
            f"{source} is not a market symbol in the universe: a copy shuffles a market's bars"
        )
    return info, dividend_adjust(bars.daily(info).frame)


def _source_range(
    body: ShufflePreviewRequest, universe: Universe, bars: BarService
) -> tuple[ShuffleDefinition, BarFrame]:
    """The copy a preview asks for and its source's bars in the range (null dates: the source's
    whole history from 1970 to its last bar before today), or a 422."""
    _, frame = _market_daily(body.source, universe, bars)
    today = dt.datetime.now(dt.UTC).date()
    if body.end is not None and body.end >= today:
        raise InvalidSyntheticError(f"The range ends on {body.end}, not before today ({today})")
    before_today = frame.time[frame.time < date_to_ts(today)]
    if len(before_today) == 0:
        raise InvalidSyntheticError(f"{body.source} has no daily bars before today")
    first = max(ts_to_date(int(before_today[0])), FIRST_DAY)
    start, end = body.start or first, body.end or ts_to_date(int(before_today[-1]))
    try:
        definition = ShuffleDefinition(
            name="PREVIEW",
            full_name="Preview",
            source=body.source,
            start=start,
            end=end,
            seed=body.seed,
            **body.model_dump(include=set(Resampling.model_fields)),
        )
        return definition, source_slice(definition, frame)
    except ValueError as exc:
        raise InvalidSyntheticError(str(exc)) from exc


@router.post("/synthetic/shuffle/preview", response_model=ShufflePreviewOut)
def preview_shuffle(
    body: ShufflePreviewRequest,
    universe: Annotated[Universe, Depends(get_universe)],
    bars: Annotated[BarService, Depends(get_bar_service)],
) -> ShufflePreviewOut:
    """What a copy draws: the source against the copy, and their sequences."""
    definition, source = _source_range(body, universe, bars)
    # Not the bars' memo: every block, seed or date tried in the dialog would take a place in it.
    drawn = resampled(source, definition)
    copy = drawn.frame
    points = chart_points(len(source))
    return ShufflePreviewOut(
        start=ts_to_date(int(source.time[0])),
        end=ts_to_date(int(source.time[-1])),
        bars=len(source),
        units=drawn.units,
        blocks=-(-drawn.units // body.block_days),
        floored=drawn.floored,
        dates=[ts_to_date(int(t)) for t in source.time[points]],
        source_close=source.close[points].tolist(),
        copy_close=copy.close[points].tolist(),
        source_measures=SequenceOut.model_validate(asdict(measures(source.time, source.close))),
        copy_measures=SequenceOut.model_validate(asdict(measures(copy.time, copy.close))),
    )


class FitRequest(BaseModel):
    """A twin's source and range (null: the source's whole history before today)."""

    source: Annotated[str, Field(min_length=1, max_length=20)]
    start: Annotated[dt.date | None, Field(ge=FIRST_DAY)] = None
    end: dt.date | None = None


class TwinStatsOut(BaseModel):
    """Daily returns' statistics (``app.data.synthetic_fit.Stats``): yearly on K2's year, %."""

    days: int
    mean_pct: float
    vol_pct: float
    skewness: float | None
    excess_kurtosis: float | None
    autocorrelation: float


class FamilyFitOut(BaseModel):
    """One family's fit on the standardised residuals (null: no shape, or it cannot hold them)."""

    distribution: Distribution
    df: float | None
    skew: float | None
    log_likelihood: float | None
    aic: float | None


class FitOut(BaseModel):
    """A synthetic twin (TY5): K2's parameters fitted to the range, each parameter's method,
    every family's fit, the source's statistics beside the twin's, what was clamped or left out."""

    start: dt.date
    end: dt.date
    shape: ReturnShape
    methods: dict[str, str]
    families: list[FamilyFitOut]
    source: TwinStatsOut
    twin: TwinStatsOut
    notes: list[str]


@router.post("/synthetic/fit", response_model=FitOut)
def fit_twin(
    body: FitRequest,
    universe: Annotated[Universe, Depends(get_universe)],
    bars: Annotated[BarService, Depends(get_bar_service)],
) -> FitOut:
    """K2's parameters fitted to a market symbol's daily returns in a range (the twin)."""
    range_ = ShufflePreviewRequest(**body.model_dump(), seed=0, method="iid")
    _, source = _source_range(range_, universe, bars)
    try:
        twin = fit(source.close[1:] / source.close[:-1] - 1)
    except ValueError as exc:
        raise InvalidSyntheticError(str(exc)) from exc
    return FitOut(
        start=ts_to_date(int(source.time[0])),
        end=ts_to_date(int(source.time[-1])),
        shape=twin.shape,
        methods=twin.methods,
        families=[FamilyFitOut.model_validate(asdict(f)) for f in twin.families],
        source=TwinStatsOut.model_validate(asdict(twin.source)),
        twin=TwinStatsOut.model_validate(asdict(twin.twin)),
        notes=twin.notes,
    )


@router.get("/synthetic", response_model=list[SyntheticOut])
def list_synthetic(
    store: Annotated[SyntheticSymbols, Depends(get_synthetic)],
) -> list[SyntheticOut]:
    """Every synthetic symbol, by symbol."""
    return [_out(revision, definition) for revision, definition in store.all()]


@router.get("/synthetic/{symbol}", response_model=SyntheticOut, responses=_NOT_FOUND)
def get_synthetic_symbol(
    symbol: SymbolPath, store: Annotated[SyntheticSymbols, Depends(get_synthetic)]
) -> SyntheticOut:
    """One synthetic symbol's definition."""
    return _out(*_found(store, symbol))


@router.get(
    "/synthetic/{symbol}/references", response_model=SyntheticReferences, responses=_NOT_FOUND
)
def synthetic_references(
    symbol: SymbolPath,
    store: Annotated[SyntheticSymbols, Depends(get_synthetic)],
    layouts: Annotated[DocumentStore, Depends(get_layouts)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    scenarios: Annotated[DocumentStore, Depends(get_scenarios)],
    drawings: Annotated[DrawingsRepository, Depends(get_drawings)],
) -> SyntheticReferences:
    """The saved layouts, watchlists, drawings and Planner scenarios that point at ``symbol``."""
    key = _found(store, symbol)[1].symbol
    # Each layout's charts (the hidden ones too).
    saved_layouts = [
        (name, cast("list[dict[str, object]]", doc["charts"])) for name, _, _, doc in layouts.list()
    ]
    return SyntheticReferences(
        layouts=[name for name, charts in saved_layouts if any(c["symbol"] == key for c in charts)],
        compared_in=[
            name
            for name, charts in saved_layouts
            if any(key in cast("list[str]", c.get("compare", [])) for c in charts)
        ],
        watchlists=[name for name, _, _, doc in watchlists.list() if _without(doc, key)],
        drawings=len(drawings.get(key).drawings),
        scenarios=[name for name, _, _, doc in scenarios.list() if _mentions(doc, key)],
    )


@router.put(
    "/synthetic/{symbol}",
    response_model=SyntheticOut,
    responses={**_CONFLICT, 422: {"description": "Invalid definition (problem+json)"}},
)
def put_synthetic(
    symbol: SymbolPath,
    body: SyntheticUpdate,
    store: Annotated[SyntheticSymbols, Depends(get_synthetic)],
    universe: Annotated[Universe, Depends(get_universe)],
    bars: Annotated[BarService, Depends(get_bar_service)],
) -> SyntheticOut:
    """Create (``revision`` 0) or edit a synthetic symbol in place; a stale ``revision`` is a 409.

    The symbol is ``SYN:`` plus the definition's ``name`` and must match the path; a name already
    taken is a 409 too (the stored revision is not 0). The last bar must be before today. A
    shuffled copy's source must be a market symbol with enough bars in the range; the source is
    stored as the universe's symbol, the range on its first and last bars, and the source's
    currency, volume and decimals are copied into the definition.
    """
    definition = body.definition
    if symbol.strip().upper() != definition.symbol:
        raise InvalidSyntheticError(f"The path says {symbol!r}, the body {definition.symbol!r}")
    today = dt.datetime.now(dt.UTC).date()
    # Before today: today's hours would still be in the future somewhere in the day. (A dwelling
    # symbol's dates come from its index; a causal one stops before today by itself.)
    match definition:
        case DwellingDefinition():
            pass
        case PairDefinition():
            definition = _pair(definition.a, definition.b, definition.op, universe)
            if symbol.strip().upper() != definition.symbol:  # a leg named by its display
                raise InvalidSyntheticError(f"This pair is {definition.symbol}, not {symbol!r}")
        case ShuffleDefinition():
            if definition.end >= today:
                raise InvalidSyntheticError(
                    f"The range ends on {definition.end}, not before today ({today})"
                )
            info, frame = _market_daily(definition.source, universe, bars)
            try:
                source = source_slice(definition, frame)
            except ValueError as exc:
                raise InvalidSyntheticError(str(exc)) from exc
            # The source as the universe names it, the range on its first and last bars.
            definition = definition.model_copy(
                update={
                    "source": info.symbol,
                    "start": ts_to_date(int(source.time[0])),
                    "end": ts_to_date(int(source.time[-1])),
                    "currency": info.currency,
                    "has_volume": info.has_volume,
                    "decimals": copy_decimals(
                        source.close, resampled(source, definition).frame.close, info.decimals
                    ),
                }
            )
        case _ if definition.last_date >= today:
            raise InvalidSyntheticError(
                f"{definition.bars} bars from {definition.first_date} end on"
                f" {definition.last_date}, not before today ({today}): start earlier or use fewer"
                " bars"
            )
        case _:
            pass
    return _out(store.put(definition, body.revision), definition)


def _leg(symbol: str, universe: Universe) -> SymbolInfo:
    info = universe.resolve(symbol)
    if info is None or is_synthetic(info):
        raise InvalidSyntheticError(
            f"{symbol} is not a market symbol in the universe: a pair joins two market symbols"
        )
    return info


def fill_pair_calendars(store: SyntheticSymbols, universe: Universe) -> None:
    """Give every pair saved before LP11 its first leg's calendar, once at start (a leg gone from
    the universe leaves it as it was: Monday to Friday)."""
    for revision, definition in store.all():
        if not isinstance(definition, PairDefinition) or definition.calendar is not None:
            continue
        first = universe.resolve(definition.a)
        if first is not None and not is_synthetic(first):
            with suppress(RevisionConflictError):  # changed meanwhile: as it is now
                store.put(definition.model_copy(update={"calendar": calendar_for(first)}), revision)


def _pair(a: str, b: str, op: Literal["ratio", "spread"], universe: Universe) -> PairDefinition:
    """A pair as saved: its legs as the universe names them, its currency (the legs', or dollars
    with the shekel leg converted), its digits and ``a``'s clock (LP7)."""
    first, second = _leg(a, universe), _leg(b, universe)
    dollars: Literal["a", "b"] | None = None
    currency = first.currency
    if first.currency != second.currency:
        currencies = {first.currency, second.currency}
        if currencies != {"USD", "ILS"}:
            raise InvalidSyntheticError(
                f"{first.display} is in {first.currency} and {second.display} in"
                f" {second.currency}: a pair converts only shekels to dollars"
            )
        dollars, currency = ("a" if first.currency == "ILS" else "b"), "USD"
    sign = "/" if op == "ratio" else MINUS
    try:
        return PairDefinition(
            a=first.symbol,
            b=second.symbol,
            op=op,
            full_name=f"{first.name} {sign} {second.name}",
            currency=currency,
            dollars=dollars,
            decimals=RATIO_DECIMALS if op == "ratio" else max(first.decimals, second.decimals),
            timezone=first.timezone,
            session_start=first.session_start,
            cash_hours=first.cash_hours,
            friday_hours=first.friday_hours,
            calendar=calendar_for(first),
        )
    except ValueError as exc:  # the same symbol twice, a symbol too long
        raise InvalidSyntheticError(str(exc)) from exc


class PairRequest(BaseModel):
    """Two market symbols (a symbol or its display name) and the formula."""

    a: Annotated[str, Field(min_length=1, max_length=20)]
    b: Annotated[str, Field(min_length=1, max_length=20)]
    op: Literal["ratio", "spread"] = "ratio"


@router.post(
    "/synthetic/pairs",
    response_model=SyntheticOut,
    responses={**_CONFLICT, 422: {"description": "Not a pair (problem+json)"}},
)
def open_pair(
    body: PairRequest,
    store: Annotated[SyntheticSymbols, Depends(get_synthetic)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> SyntheticOut:
    """The pair of ``a`` and ``b`` (LP7): the saved one when it exists, else saved now (typing
    ``AAPL/SPY`` in the symbol search opens it the same way every time). A name held by another
    kind of synthetic symbol is a 409."""
    definition = _pair(body.a, body.b, body.op, universe)
    found = store.get(definition.symbol)
    if found is not None:
        if not isinstance(found[1], PairDefinition):
            raise RevisionConflictError(f"{definition.symbol} is another synthetic symbol")
        return _out(*found)
    try:
        return _out(store.put(definition, 0), definition)
    except RevisionConflictError:  # saved meanwhile (another tab typed it too)
        return _out(*_found(store, definition.symbol))


@router.delete(
    "/synthetic/{symbol}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_synthetic(
    symbol: SymbolPath,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[SyntheticSymbols, Depends(get_synthetic)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    drawings: Annotated[DrawingsRepository, Depends(get_drawings)],
) -> None:
    """Delete a synthetic symbol: out of every watchlist, its drawings, then the definition.

    The clean-up runs under the store's lock after the revision check, so no edit of the symbol
    can slip in between; a watchlist saved meanwhile elsewhere is read again and cleaned too.
    """
    key = _found(store, symbol)[1].symbol

    def clean_up() -> None:
        for name, *_ in watchlists.list():
            while (found := watchlists.get(name)) is not None:
                cleaned = _without(found[1], key)
                if cleaned is None:
                    break
                try:
                    watchlists.put(name, found[0], cleaned)
                    break
                except RevisionConflictError:  # saved meanwhile: read it again (V4)
                    continue
        drawings.delete(key)

    store.delete(key, revision, before=clean_up)
