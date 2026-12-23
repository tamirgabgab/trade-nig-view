"""``/api/screens`` - the free screener (LP9, ADR 0161).

A run screens a watchlist or the trading universe on each symbol's last closed daily bar
(``app.analysis.screen``): a background job (``/planner/jobs`` has its progress and Stop; a
stopped run returns the symbols reached, marked partial). Saved screens are their own document
store in ``app.db`` (so the backup holds them), renamed, deleted and imported merged by name; the
last whole run of a saved screen is kept beside it, with the hash of the filters and the source it
ran, and listed with it while they are the same (read in milliseconds).
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated, Any, cast, get_args

import numpy as np
from fastapi import APIRouter, Depends, Query, Request, Response

from app.analysis.expr_eval import BARS_SINCE, PREFIX, Compiled, Context, Values
from app.analysis.screen import (
    FIELDS,
    REGIMES,
    Fields,
    check_age,
    expressions,
    indicator_label,
    judge,
)
from app.analysis.watch import operand_label
from app.api.deps import get_bar_service, get_universe, get_watchlists
from app.api.ideas import why
from app.api.jobs import Cancelled, JobOut, Jobs, Tick, get_planner_jobs, job_out
from app.api.sectors import NO_SECTOR, placed
from app.api.watchlists import TEL_AVIV_GROUP, list_watchlists
from app.backtest.market import close_times, last_closed
from app.backtest.signals import IndicatorSource
from app.data.alerts import WatchScope
from app.data.bar_service import SPARK_BARS, BarService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import IndicatorSpec, check_higher, resolve_params
from app.models.bars import BarFrame, FloatArray, Interval, ts_to_iso_dates
from app.models.layouts import DocumentName
from app.models.screens import (
    SCHEMA_VERSION,
    Column,
    FieldId,
    FieldInfo,
    FieldValues,
    FilterRow,
    LeftOut,
    ScreenBody,
    ScreenDocument,
    ScreenFields,
    ScreenFilters,
    ScreenHit,
    ScreenImport,
    ScreenList,
    ScreenOperand,
    ScreenRename,
    ScreenResult,
    ScreenRunRequest,
    ScreenSource,
    ScreenUpdate,
)
from app.models.symbols import Sector, SymbolInfo
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["screens"])

JOB_KIND = "screen"
DAILY = Interval.D1
#: The longer intervals an indicator of a screen may be computed on (LP8's, longer than a day).
LONGER = (Interval.W1, Interval.M1)
#: Columns every result shows, before the ones its rows read.
ALWAYS = ("price", "age_days", "change_pct")
#: The sector field's names, by its value: a fixed list, so a saved screen's sector stays the same
#: whatever the universe's order (``placed``'s groups are these sectors and Tel Aviv).
SECTORS = (*get_args(Sector), TEL_AVIV_GROUP, NO_SECTOR)

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere, or the new name is taken (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No screen with this name (problem+json)"}
}


class ScreenNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "screen_not_found"


class InvalidScreenError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_screen"


class WatchlistMissingError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "watchlist_not_found"


def get_screens(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.screens)


def get_screen_results(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.screen_results)


Store = Annotated[DocumentStore, Depends(get_screens)]
Results = Annotated[DocumentStore, Depends(get_screen_results)]


def now() -> datetime:
    """The server's clock (a test moves it)."""
    return datetime.now(UTC)


# --- The filters' indicators ----------------------------------------------------------------------


def blocked(spec: IndicatorSpec) -> str | None:
    """Why ``spec`` gives no honest value on a daily bar's screen (None: it does): an intraday
    one is empty on daily bars, and one drawn to the left of its bar (``pivots``) has no value on
    the last bar by design."""
    if spec.intraday_only:
        return f"{spec.name} has values on intraday bars only"
    if spec.display_shift(spec.defaults()) > 0:
        return f"{spec.name} is confirmed bars later: it has no value on the last bar"
    return None


@dataclass(frozen=True, slots=True)
class Checked:
    """A screen's indicators as the registry takes them."""

    specs: list[IndicatorSpec]
    params: list[dict[str, Any]]
    expressions: dict[str, Compiled]


def check(filters: ScreenFilters) -> Checked:
    """Refuse an indicator the screen cannot read (blocked, a bad parameter, an interval not
    longer than a day) and an output it does not have, before anything runs."""
    specs: list[IndicatorSpec] = []
    params: list[dict[str, Any]] = []
    for ind in filters.indicators:
        spec = get_spec(ind.id)
        reason = blocked(spec)
        if reason is not None:
            raise InvalidScreenError(reason)
        params.append(dict(resolve_params(spec, ind.params)))
        if ind.interval is not None:
            check_higher(spec, ind.interval, DAILY)
        specs.append(spec)
    try:
        check_age(filters)
    except ValueError as e:
        raise InvalidScreenError(str(e)) from None
    names = [set(s.rule_outputs()) for s in specs]
    for group in filters.groups:
        for row in group.rows:
            for side in row.sides:
                if side.indicator is not None and side.output not in names[side.indicator]:
                    spec = specs[side.indicator]
                    raise InvalidScreenError(f"{spec.name} has no output {side.output!r}")
    return Checked(specs, params, expressions(filters, DAILY))


def columns(filters: ScreenFilters, checked: Checked) -> list[Column]:
    """``ALWAYS``, then every field and indicator output the rows read, in their order."""
    keys: list[str] = list(ALWAYS)

    def add(side: ScreenOperand) -> None:
        key = side.field or (
            f"{side.indicator}:{side.output}" if side.indicator is not None else None
        )
        if side.expr is not None:
            key = PREFIX + side.expr
        if key is not None and key not in keys:
            keys.append(key)

    for group in filters.groups:
        for row in group.rows:
            for side in row.sides:
                add(side)
    out: list[Column] = []
    for key in keys:
        if key.startswith(PREFIX):
            c = checked.expressions[key[len(PREFIX) :]]
            kind = "label" if c.kind == "bool" else "price" if c.price else "ratio"
            out.append(Column(key=key, label=c.text, kind=kind))
            continue
        if key in FIELDS:
            f = FIELDS[key]
            out.append(Column(key=key, label=f.label, kind=f.kind))
            continue
        i, output = key.split(":", 1)
        spec = checked.specs[int(i)]
        label = indicator_label(spec, filters.indicators[int(i)], checked.params[int(i)])
        if len(spec.outputs) > 1:
            label += " · " + next(o.label for o in spec.outputs if o.name == output)
        out.append(Column(key=key, label=label, kind="price" if spec.overlay else "ratio"))
    return out


# --- A run ----------------------------------------------------------------------------------------


def symbols_of(source: ScreenSource, universe: Universe, watchlists: DocumentStore) -> list[str]:
    """The source's symbols, in order."""
    if source.universe is not None:
        return [info.symbol for info in universe.symbols]
    lists = list_watchlists(universe, watchlists).watchlists
    found = next((w for w in lists if w.name == source.watchlist), None)
    if found is None:
        raise WatchlistMissingError(f"No watchlist named {source.watchlist!r}")
    return [s for section in found.sections for s in section.symbols]


def scope_symbols(scope: WatchScope, universe: Universe, watchlists: DocumentStore) -> list[str]:
    """A watcher's symbols (NT2): its watchlist's or the trading universe's, each instrument
    once (an alias is the same one). The research universe's members are the nightly check's."""
    if scope.universe == "research":
        return []
    source = ScreenSource(watchlist=scope.watchlist, universe=scope.universe)
    listed = symbols_of(source, universe, watchlists)
    return list(dict.fromkeys(i.symbol if (i := universe.resolve(s)) else s for s in listed))


def sector_index(universe: Universe) -> Callable[[str], int]:
    """A symbol's sector, as the ``sector`` field's index into ``SECTORS``."""
    _, place = placed(universe)
    return lambda symbol: SECTORS.index(place.get(symbol, (NO_SECTOR, False))[0])


@dataclass(frozen=True, slots=True)
class _Screened:
    info: SymbolInfo
    day: str  # its last closed bar, 'YYYY-MM-DD'
    passed: bool | None
    values: dict[str, float | str | None]
    reason: str | None
    spark: list[float]  # the closes of its last closed bars, oldest first (FL1, ADR 0245)


def _expression_value(v: float, c: Compiled) -> float | str | None:
    if not np.isfinite(v):
        return None
    return ("true" if v else "false") if c.kind == "bool" else v


def _value(
    key: str, at: int, fields: Values, outputs: list[dict[str, FloatArray]], checked: Checked
) -> float | str | None:
    if key.startswith(PREFIX):
        return _expression_value(float(fields[key][at]), checked.expressions[key[len(PREFIX) :]])
    if key in FIELDS:
        v = float(fields[key][at])
        if not np.isfinite(v):
            return None
        if key == "regime":
            return REGIMES[int(np.sign(v)) + 1]
        return SECTORS[int(v)] if key == "sector" else v
    i, output = key.split(":", 1)
    v = float(outputs[int(i)][output][at])
    return v if np.isfinite(v) else None


def _reason(  # noqa: PLR0911 - one reason a kind of operand
    side: ScreenOperand | FilterRow | None,
    filters: ScreenFilters,
    checked: Checked,
    info: SymbolInfo,
    bars: int,
) -> str:
    """Why a value a row reads is missing on the last bar."""
    if side is None:  # pragma: no cover - an undecided verdict always names its operand
        return "a value is missing on the last bar"
    if isinstance(side, FilterRow):
        label = operand_label(side.left, filters, checked.specs, checked.params)
        assert side.right is not None  # noqa: S101 - the row's validator
        low, high = sorted(cast(tuple[float, float], (side.right.value, side.until)))
        return (
            f"{label} has no state yet: it is between {fmt(low, 'number')} and "
            f"{fmt(high, 'number')}, and was not outside them within the last "
            f"{fmt(BARS_SINCE, 'count')} bars"
        )
    if side.expr is not None:
        need = checked.expressions[side.expr].lookback
        if bars < need:
            return _too_young(side.expr, need, bars)
        return f"{side.expr} has no value on the last bar"
    if side.field is not None:
        f = FIELDS[side.field]
        if side.field in ("volume", "volume_ratio") and not info.has_volume:
            return "no volume"
        if bars < f.bars + side.ago:
            return _too_young(f.label, f.bars + side.ago, bars)
        return f"{f.label} has no value on the last bar"
    assert side.indicator is not None  # noqa: S101 - a value side is never missing
    spec = checked.specs[side.indicator]
    label = indicator_label(
        spec, filters.indicators[side.indicator], checked.params[side.indicator]
    )
    need = spec.warmup(checked.params[side.indicator]) + 1 + side.ago
    if filters.indicators[side.indicator].interval is None and bars < need:
        return _too_young(label, need, bars)
    return f"{label} has no value on the last bar (not warmed up, or no data)"


def _dmy(day: str) -> str:
    """An ISO day as the screen shows dates (DD/MM/YYYY, ADR 0079)."""
    return date.fromisoformat(day).strftime("%d/%m/%Y")


def _too_young(label: str, need: int, bars: int) -> str:
    return f"too young: {label} needs {fmt(need, 'count')} daily bars, it has {fmt(bars, 'count')}"


def _screen_one(
    symbol: str,
    filters: ScreenFilters,
    checked: Checked,
    cols: list[Column],
    service: BarService,
    sector_of: Callable[[str], int],
    at_time: datetime,
) -> _Screened | LeftOut:
    try:
        result = service.get_bars(symbol, DAILY, limit=1_000_000_000, seconds=True, positive=False)
    except (ChartLabError, ValueError) as e:
        return LeftOut(symbol=symbol, reason=f"no data: {why(e)}")
    info = result.symbol
    at = last_closed(result.frame.time, DAILY, info, at_time)
    if at < 0:
        return LeftOut(symbol=info.symbol, reason="no closed daily bar yet")
    frame = result.frame.take(slice(0, at + 1))
    clock = at_time.timestamp()

    def bars(sym: str, interval: Interval) -> BarFrame:
        return service.get_bars(
            sym, interval, limit=1_000_000_000, seconds=True, positive=False
        ).frame

    def context(interval: Interval) -> BarFrame:
        own = service.get_bars(symbol, interval, limit=1_000_000_000, positive=False)
        return own.frame.take(close_times(own.frame.time, interval, own.symbol) <= clock)

    source = IndicatorSource(frame, DAILY, context, LONGER, info, bars)
    quiet = np.errstate(all="ignore") if bool(np.any(frame.close <= 0)) else nullcontext()
    with quiet:
        try:
            outputs = [
                source(ind.id, ind.interval, params)
                for ind, params in zip(filters.indicators, checked.params, strict=True)
            ]
        except (ChartLabError, ValueError) as e:
            return LeftOut(symbol=info.symbol, reason=f"no data: {why(e)}")

        def own(spec_id: str, params: Mapping[str, object]) -> Mapping[str, FloatArray]:
            return source(spec_id, None, params)

        fields = Values(
            Fields(
                frame,
                own,
                close_times(frame.time, DAILY, info).astype(np.float64),
                clock,
                sector_of(info.symbol),
                info.has_volume,
            ),
            checked.expressions,
            Context(frame, own, calendar_for(info)),
        )
        try:
            verdict = judge(filters.groups, frame, [*outputs, fields])
            values = {c.key: _value(c.key, at, fields, outputs, checked) for c in cols}
        except (ChartLabError, ValueError) as e:
            return LeftOut(symbol=info.symbol, reason=f"no data: {why(e)}")
    reason = None
    if verdict.passed is None:
        reason = _reason(verdict.missing, filters, checked, info, len(frame))
    day = ts_to_iso_dates(frame.time[at:])[0]
    spark = [float(c) for c in frame.close[-SPARK_BARS:]]
    return _Screened(info, day, verdict.passed, values, reason, spark)


def run(
    body: ScreenBody,
    service: BarService,
    universe: Universe,
    watchlists: DocumentStore,
    tick: Tick,
) -> ScreenResult:
    """Screen every symbol of the source (module docstring); stopped, the ones reached."""
    checked = check(body.filters)
    cols = columns(body.filters, checked)
    sector_of = sector_index(universe)
    listed = symbols_of(body.source, universe, watchlists)
    # Each instrument once (an alias is the same one).
    symbols = list(dict.fromkeys(i.symbol if (i := universe.resolve(s)) else s for s in listed))
    at_time = now()
    done: list[_Screened | LeftOut] = []
    partial = False
    for k, symbol in enumerate(symbols):
        try:
            tick(k / len(symbols))
        except Cancelled:
            partial = True
            break
        done.append(_screen_one(symbol, body.filters, checked, cols, service, sector_of, at_time))
    # A last bar behind the newest on its calendar is left out (the user's answer 9).
    screened = [s for s in done if isinstance(s, _Screened)]
    newest: dict[str, str] = {}
    for s in screened:
        cal = calendar_for(s.info)
        newest[cal] = max(newest.get(cal, s.day), s.day)
    rows: list[ScreenHit] = []
    left: list[LeftOut] = []
    failed = 0
    for s in done:
        if isinstance(s, LeftOut):
            left.append(s)
            continue
        latest = newest[calendar_for(s.info)]
        if s.day < latest:
            left.append(
                LeftOut(
                    symbol=s.info.symbol,
                    reason=f"stale: its last bar is {_dmy(s.day)}, others' {_dmy(latest)}",
                )
            )
        elif s.passed is None:
            left.append(LeftOut(symbol=s.info.symbol, reason=s.reason or ""))
        elif s.passed:
            rows.append(
                ScreenHit(
                    symbol=s.info.symbol,
                    time=s.day,
                    decimals=s.info.decimals,
                    values=s.values,
                    spark=s.spark,
                )
            )
        else:
            failed += 1
    return ScreenResult(
        computed_at=now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        columns=cols,
        rows=rows,
        left_out=left,
        failed=failed,
        total=len(symbols),
        partial=partial,
    )


# --- Saved screens --------------------------------------------------------------------------------


def body_hash(body: ScreenBody) -> str:
    """The filters and the source, as a stored result was computed for."""
    text = json.dumps(body.model_dump(mode="json", include={"filters", "source"}), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _stored(body: ScreenBody) -> Document:
    return {
        "schema_version": SCHEMA_VERSION,
        **body.model_dump(mode="json", include={"filters", "source"}),
    }


def _body_of(document: Document) -> ScreenBody:
    return ScreenBody.model_validate({k: document[k] for k in ("filters", "source")})


def _result_of(results: DocumentStore, name: str, body: ScreenBody) -> ScreenResult | None:
    got = results.get(name)
    if got is None or got[1].get("hash") != body_hash(body):
        return None
    return ScreenResult.model_validate(got[1]["result"])


def _document(
    name: str, revision: int, updated_at: str, document: Document, results: DocumentStore
) -> ScreenDocument:
    body = _body_of(document)
    return ScreenDocument(
        name=name,
        revision=revision,
        updated_at=updated_at,
        filters=body.filters,
        source=body.source,
        result=_result_of(results, name, body),
    )


def _list(store: DocumentStore, results: DocumentStore) -> ScreenList:
    rows = sorted(store.list(), key=lambda row: row[0].casefold())
    return ScreenList(screens=[_document(n, r, u, d, results) for n, r, u, d in rows])


def _drop_result(results: DocumentStore, name: str) -> None:
    revision = results.revision(name)
    if revision:
        results.delete(name, revision)


@router.get("/screens/fields", response_model=ScreenFields)
def screen_fields() -> ScreenFields:
    """The fields a row can read, with the sector and regime names behind their values."""
    return ScreenFields(
        fields=[
            FieldInfo(id=f.id, label=f.label, kind=f.kind, description=f.description)
            for f in FIELDS.values()
        ],
        sectors=list(SECTORS),
        regimes=list(REGIMES),
    )


#: A full watchlist and the chart's symbol, as ``/quotes``.
MAX_VALUE_SYMBOLS = 201
#: How long a symbol's fields are served before they are computed again (in the background,
#: served meanwhile), and a symbol without values (no bars yet) before it is tried again.
VALUES_TTL_S = 300.0
LEFT_OUT_TTL_S = 60.0
_ALL_FIELDS = [Column(key=f.id, label=f.label, kind=f.kind) for f in FIELDS.values()]


def values_of(symbol: str, service: BarService, universe: Universe) -> _Screened | LeftOut:
    """Every field of ``symbol`` on its last closed daily bar: a run's own code with no filter,
    read from the cache (nothing downloads)."""
    filters = ScreenFilters()
    return _screen_one(
        symbol,
        filters,
        check(filters),
        _ALL_FIELDS,
        service.cache_only(),
        sector_index(universe),
        now(),
    )


class FieldValuesCache:
    """XY4's watchlist columns: each symbol's fields computed once, in the background (a cold
    list of 200 takes seconds), then served for ``VALUES_TTL_S`` and served while computed again.
    Only a symbol never computed is pending: the page asks again soon, as for ``/quotes``."""

    def __init__(
        self,
        compute: Callable[[str], _Screened | LeftOut],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._compute = compute
        self._clock = clock
        self._entries: dict[str, tuple[float, _Screened | LeftOut]] = {}
        self._running: set[str] = set()
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="field-values")

    def get(self, symbols: list[str]) -> list[_Screened | LeftOut | None]:
        """Each symbol's entry (None: pending), starting the computation of the missing or old."""
        at = self._clock()
        out: list[_Screened | LeftOut | None] = []
        with self._lock:
            for symbol in symbols:
                hit = self._entries.get(symbol)
                ttl = LEFT_OUT_TTL_S if hit and isinstance(hit[1], LeftOut) else VALUES_TTL_S
                if (hit is None or at - hit[0] >= ttl) and symbol not in self._running:
                    self._running.add(symbol)
                    self._pool.submit(self._run, symbol)
                out.append(None if hit is None else hit[1])
        return out

    def _run(self, symbol: str) -> None:
        try:
            got = self._compute(symbol)
        except Exception as e:
            got = LeftOut(symbol=symbol, reason=f"no data: {why(e)}")
        with self._lock:
            self._entries[symbol] = (self._clock(), got)
            self._running.discard(symbol)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


def get_field_values(request: Request) -> FieldValuesCache:
    return cast("FieldValuesCache", request.app.state.field_values)


@router.get("/screens/values", response_model=list[FieldValues])
def field_values(
    cache: Annotated[FieldValuesCache, Depends(get_field_values)],
    symbols: Annotated[str, Query(description="Comma-separated, e.g. 'AAPL,^GSPC'")],
    fields: Annotated[list[FieldId], Query(min_length=1)],
) -> list[FieldValues]:
    """The screener's fields of each symbol on its last closed daily bar (XY4's watchlist
    columns), from ``FieldValuesCache``: ``pending`` until first computed. A symbol whose last
    bar is behind the newest of its calendar's keeps its values, with why."""
    requested = list(dict.fromkeys(s.strip() for s in symbols.split(",") if s.strip()))
    requested = requested[:MAX_VALUE_SYMBOLS]
    done = cache.get(requested)
    newest: dict[str, str] = {}
    for s in done:
        if isinstance(s, _Screened):
            cal = calendar_for(s.info)
            newest[cal] = max(newest.get(cal, s.day), s.day)
    out: list[FieldValues] = []
    for asked, s in zip(requested, done, strict=True):
        if not isinstance(s, _Screened):
            reason = None if s is None else s.reason
            out.append(
                FieldValues(symbol=asked, time=None, values={}, reason=reason, pending=s is None)
            )
            continue
        latest = newest[calendar_for(s.info)]
        stale = f"stale: its last bar is {_dmy(s.day)}, others' {_dmy(latest)}"
        out.append(
            FieldValues(
                symbol=asked,
                time=s.day,
                values={f: s.values[f] for f in fields},
                reason=stale if s.day < latest else None,
                pending=False,
            )
        )
    return out


@router.get("/screens", response_model=ScreenList)
def list_screens(store: Store, results: Results) -> ScreenList:
    """Every saved screen, by name, each with its last whole run while its filters are the
    same."""
    return _list(store, results)


@router.put("/screens/{name}", response_model=ScreenDocument, responses=_CONFLICT)
def put_screen(
    name: DocumentName, body: ScreenUpdate, store: Store, results: Results
) -> ScreenDocument:
    """Create (``revision`` 0) or replace a screen; a stale ``revision`` is a 409."""
    check(body.filters)
    document = _stored(body)
    revision, updated_at = store.put(name, body.revision, document)
    return _document(name, revision, updated_at, document, results)


@router.post(
    "/screens/{name}/rename", response_model=ScreenDocument, responses={**_NOT_FOUND, **_CONFLICT}
)
def rename_screen(
    name: DocumentName, body: ScreenRename, store: Store, results: Results
) -> ScreenDocument:
    """Give a screen another name (its last result goes with it); a stale ``revision`` or a taken
    name is a 409."""
    revision, document, updated_at = store.rename(name, body.name, body.revision)
    if body.name != name:
        kept = results.get(name)
        _drop_result(results, body.name)
        if kept is not None:
            results.put_all({body.name: kept[1]})
            _drop_result(results, name)
    return _document(body.name, revision, updated_at, document, results)


@router.delete(
    "/screens/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_screen(
    name: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Store,
) -> None:
    """Delete a screen; a stale ``revision`` is a 409. Its last result stays (listed again only
    with the same filters and source: an Undo puts them back)."""
    store.delete(name, revision)


@router.post("/screens/import", response_model=ScreenList)
def import_screens(body: ScreenImport, store: Store, results: Results) -> ScreenList:
    """Put these screens in, merged by name: Settings' import and an Undo. A stored result whose
    filters differ from the imported ones is no longer listed. Checked as a save is (422)."""
    for screen in body.screens:
        check(screen.filters)
    store.put_all({s.name: _stored(s) for s in body.screens})
    return _list(store, results)


@router.post("/screens/run", response_model=JobOut)
def run_screen(
    body: ScreenRunRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
    store: Store,
    results: Results,
) -> JobOut:
    """Start a run (its filters checked first: a 422 before any job); ``/planner/jobs`` has its
    progress and Stop. A saved screen's whole run is stored with it."""
    check(body.filters)
    symbols_of(body.source, universe, watchlists)

    def work(tick: Tick) -> ScreenResult:
        result = run(body, service, universe, watchlists, tick)
        # Only the saved screen's own filters and source: an edited draft run under its name is not.
        saved = None if body.name is None else store.get(body.name)
        mine = saved is not None and body_hash(_body_of(saved[1])) == body_hash(body)
        if body.name is not None and mine and not result.partial:
            results.put_all(
                {body.name: {"hash": body_hash(body), "result": result.model_dump(mode="json")}}
            )
        return result

    return job_out(jobs.start(JOB_KIND, work))


@router.get("/screens/jobs/{job_id}", response_model=ScreenResult)
def run_result(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> ScreenResult:
    """The run's result (a stopped one's: the symbols reached, ``partial``)."""
    return jobs.result(job_id, ScreenResult)
