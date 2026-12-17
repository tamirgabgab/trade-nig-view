"""``/api/journal`` - the decision journal (DT13, ADR 0133). Paper only: nothing is sent anywhere.

* ``POST /api/journal``: record a decision (entered or skipped) with the user's confidence. The
  server stamps the time and freezes every input at that moment: DT4's size and evidence level and
  DT5's verdict, computed again by ``/trade-plan/size``'s own code from the Check tab's request;
  DT11's calibrated probability from the Odds tab's last Run (null with its reason otherwise); G1's
  regime and volatility rank on the last closed bar; DT2's place in the session; the History
  form's setup. A decision that entered against a BLOCK, or larger than DT4's size, is marked as
  breaking the rules. Today's entries (DT5) is never touched, and DT5 never reads the journal.
* ``GET /api/journal``: every decision, newest first, each outcome joined once its exit or window
  has closed (``app.analysis.decisions``, DT1's rule) and appended, never recomputed; the
  calibration of the user's confidence against DT11's and a constant; the rules' table.
* ``POST /api/journal/{id}/note`` and ``/void``: a line added later; a mistake marked out of the
  scores. Nothing is ever changed or deleted (``app.storage.decisions``).
* ``/api/journal/tags`` and ``PUT /api/journal/{id}/tags`` (LP3, ADR 0151): the setup, mistake and
  emotion tags, and a decision's. A tag is a label kept beside the journal
  (``app.storage.journal_tags``), never part of the frozen decision: no number changes.
* ``GET /api/journal``'s ``lessons`` (LP4, ADR 0153): what each tag made or cost, a weekday x
  hour heatmap and each day's R (``app.analysis.lessons``), from the same entries the list
  shows, after their outcomes are joined: read only, no outcome computed a second time.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from statistics import NormalDist
from typing import Annotated, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field, StringConstraints

from app.analysis import decisions as dc
from app.analysis import lessons as ls
from app.analysis import position_size as ps
from app.analysis import session_clock as sc
from app.analysis import setup_history as sh
from app.api.agents import Desk, clock, get_desk
from app.api.deps import get_bar_service, get_earnings, get_live_feed
from app.api.setup_history import SetupSpec, flat_last
from app.api.strategies import bar_times
from app.api.trade_size import EdgeIn, SizeRequest, get_day_entries, post_size
from app.backtest.market import close_times, open_times
from app.data.bar_service import BarService, LiveMinutes
from app.errors import ChartLabError
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, Interval
from app.models.lessons import (
    FamilyQuery,
    JournalLessons,
    LessonCell,
    LessonDay,
    TagLesson,
)
from app.models.settings import HHMM, JournalSettings
from app.models.symbols import SymbolInfo
from app.storage.decisions import Decisions, Row
from app.storage.documents import DocumentStore
from app.storage.journal_tags import Group, JournalTags, Tag, TagNameTakenError

router = APIRouter(tags=["journal"])

DecisionId = Annotated[str, Field(pattern=r"^[0-9a-f]{12}$")]


class DecisionNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "decision_not_found"


class InvalidDecisionError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_decision"


class TagNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "tag_not_found"


class TagTakenError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "tag_name_taken"


def get_decisions(request: Request) -> Decisions:
    return cast("Decisions", request.app.state.decisions)


def get_journal_tags(request: Request) -> JournalTags:
    return cast("JournalTags", request.app.state.journal_tags)


TagIds = Annotated[list[int], Field(max_length=30)]


def _check_tags(tags: JournalTags, ids: list[int]) -> list[int]:
    known = {t.id for t in tags.tags()}
    if unknown := sorted(set(ids) - known):
        raise InvalidDecisionError(f"No tag {unknown[0]}")
    return sorted(set(ids))


# --- recording ----------------------------------------------------------------------------------


class OddsIn(BaseModel):
    """DT11's numbers from the Odds tab's last Run on this drawing and this last bar."""

    p: float | None = Field(ge=0, le=1, description="The calibrated P(target before stop)")
    why: str | None = Field(default=None, max_length=300, description="No p: why")
    origin_time: str | int = Field(description="The bar it was computed on")
    beats_constant: bool | None = None
    brier: float | None = None
    brier_constant: float | None = None


class DecisionIn(BaseModel):
    size: SizeRequest = Field(description="The Check request: DT4 and DT5 run on it again")
    interval: Interval
    adjusted: bool = True
    h: int = Field(ge=1, le=250, description="The window in bars (the drawing's width)")
    flat_by: str | None = Field(default=None, pattern=HHMM)
    entered: bool
    confidence: int = Field(ge=1, le=99, description="P(target before stop), in percent")
    units: float | None = Field(
        default=None, gt=0, le=1e12, description="The size taken; null: DT4's"
    )
    note: str = Field(default="", max_length=500)
    odds: OddsIn | None = None
    odds_missing: str | None = Field(
        default=None, max_length=120, description="No Odds: why (not run, a new bar since)"
    )
    setup: SetupSpec | None = Field(default=None, description="The History form's setup")
    tags: TagIds = Field(
        default_factory=list[int], description="Its tags (LP3): kept beside it, not frozen in it"
    )


class DecisionSize(BaseModel):
    """DT4 at the moment of the decision."""

    price: float
    units: float
    binding: str | None
    kelly: float | None
    reward_risk: float | None
    level: ps.Level
    cap: float
    fresh_price: float | None
    fresh_age_s: float | None


class DecisionReason(BaseModel):
    code: str
    block: bool
    text: str


class DecisionCheck(BaseModel):
    """DT5 at the moment of the decision."""

    passed: bool
    reasons: list[DecisionReason]


class DecisionRegime(BaseModel):
    regime: int | None = Field(description="1 trend, 0 random, -1 reversion (G1); null: none yet")
    hv_rank: float | None = Field(description="The volatility's percentile (G1)")


class DecisionSession(BaseModel):
    minutes_in: float | None = Field(description="Since the session's open; null: outside it")
    minutes_left: float | None
    note: str | None


class DecisionRecord(BaseModel):
    """A decision and every input as they were when it was made: never changed afterwards."""

    time: int = Field(description="When it was recorded (UTC s, the server's clock)")
    symbol: str
    interval: Interval
    adjusted: bool
    side: Literal["long", "short"]
    entry: float
    stop: float
    target: float
    h: int
    flat_by: str | None
    immediate: bool
    reference: float = Field(description="The price then: a resting order's limit or stop")
    decimals: int = Field(description="The symbol's price precision, for the display")
    entered: bool
    confidence: int
    units: float
    note: str
    odds: OddsIn | None
    odds_missing: str | None
    size: DecisionSize
    check: DecisionCheck
    regime: DecisionRegime
    session: DecisionSession
    setup: SetupSpec | None
    history: EdgeIn | None = Field(description="DT1's numbers the size used; null: no Run")
    broke: list[Literal["block", "size"]] = Field(
        description="Entered against a BLOCK, or larger than DT4's size"
    )


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


def _closed(frame: BarFrame, interval: Interval, info: SymbolInfo, now: float) -> BarFrame:
    return frame.take(close_times(frame.time, interval, info) <= now)


def _regime(past: BarFrame) -> DecisionRegime:
    if len(past) == 0:
        return DecisionRegime(regime=None, hv_rank=None)
    reg = float(CATALOG["regime"].run(past)["regime"][-1])
    rank = float(CATALOG["hv_percentile"].run(past)["rank"][-1])
    return DecisionRegime(regime=int(reg) if math.isfinite(reg) else None, hv_rank=_num(rank))


def _session(info: SymbolInfo, now: int) -> DecisionSession:
    if not sc.supported(info):
        return DecisionSession(
            minutes_in=None, minutes_left=None, note="not checked on this calendar"
        )
    opens, closes, _ = sc.hours(info, None)
    i = int(sc.session_index(np.array([now]), opens)[0])
    if not opens[i] <= now < closes[i]:
        return DecisionSession(minutes_in=None, minutes_left=None, note="outside the session")
    return DecisionSession(
        minutes_in=(now - int(opens[i])) / 60, minutes_left=(int(closes[i]) - now) / 60, note=None
    )


def _origin_seconds(origin: str | int) -> int:
    if isinstance(origin, int):
        return origin
    return int(datetime.combine(date.fromisoformat(origin), datetime.min.time(), UTC).timestamp())


@router.post("/journal", response_model=DecisionRecord)
def post_decision(
    body: DecisionIn,
    decisions: Annotated[Decisions, Depends(get_decisions)],
    tags: Annotated[JournalTags, Depends(get_journal_tags)],
    service: Annotated[BarService, Depends(get_bar_service)],
    live: Annotated[LiveMinutes | None, Depends(get_live_feed)],
    desk: Annotated[Desk, Depends(get_desk)],
    entries: Annotated[DocumentStore, Depends(get_day_entries)],
    earnings: Annotated[DocumentStore, Depends(get_earnings)],
    now_: Annotated[datetime, Depends(clock)],
    response: Response,
) -> DecisionRecord:
    """Record a decision with every input frozen (module docstring)."""
    now = int(now_.timestamp())
    picked = _check_tags(tags, body.tags)
    if body.odds is not None and _origin_seconds(body.odds.origin_time) > now:
        raise InvalidDecisionError("The Odds Run is of a bar after now")
    got = service.get_bars(body.size.symbol, body.interval, adjusted=body.adjusted, limit=5000)
    info = got.symbol
    past = _closed(got.frame, body.interval, info, now)
    # DT11's p is the model's at the decision only on the last closed bar (DT16, DT-D4); the
    # check then reads no p either.
    odds, size = body.odds, body.size
    odds_missing = None if odds is not None else body.odds_missing or "not run"
    last = bar_times(past.time[-1:], body.interval) if len(past) else []
    if odds is not None and [odds.origin_time] != last:
        odds, odds_missing = None, "the drawing's entry is not the last closed bar"
        size = size.model_copy(update={"odds_p": None})
    sized = post_size(size, service, live, desk, entries, earnings, now_)
    # A stale price would misclass a resting order (limit or stop): the last close then.
    reference = sized.fresh.price if sized.fresh.fresh else None
    if reference is None and len(past) > 0:
        reference = float(past.close[-1])
    reference = reference if reference is not None else sized.fresh.price
    if reference is None:
        raise InvalidDecisionError(f"{body.size.symbol}: no price at the decision")
    units = sized.units if body.units is None else body.units
    broke: list[Literal["block", "size"]] = []
    if body.entered and not sized.check.passed:
        broke.append("block")
    if body.entered and units > sized.units:
        broke.append("size")
    frozen = DecisionRecord(
        time=now,
        symbol=info.symbol,
        interval=body.interval,
        adjusted=body.adjusted,
        side=sized.side,
        entry=body.size.entry,
        stop=body.size.stop,
        target=body.size.target,
        h=body.h,
        flat_by=body.flat_by if body.interval.is_intraday else None,
        immediate=body.size.immediate,
        reference=reference,
        decimals=info.decimals,
        entered=body.entered,
        confidence=body.confidence,
        units=units,
        note=body.note,
        odds=odds,
        odds_missing=odds_missing,
        size=DecisionSize(
            price=sized.price,
            units=sized.units,
            binding=sized.binding,
            kelly=sized.kelly,
            reward_risk=sized.reward_risk,
            level=sized.ladder.level,
            cap=sized.ladder.cap,
            fresh_price=sized.fresh.price,
            fresh_age_s=sized.fresh.age_s,
        ),
        check=DecisionCheck(
            passed=sized.check.passed,
            reasons=[
                DecisionReason(code=r.code, block=r.block, text=r.text) for r in sized.check.reasons
            ],
        ),
        regime=_regime(past),
        session=_session(info, now),
        setup=body.setup,
        history=body.size.edge,
        broke=broke,
    )
    decision_id = uuid.uuid4().hex[:12]
    decisions.append(decision_id, "decision", now, frozen.model_dump(mode="json"))
    tags.set_for(decision_id, picked)
    response.headers["Location"] = f"/api/journal/{decision_id}"  # NT4's 'I took it' links it
    return frozen


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


def _known(decisions: Decisions, decision_id: str) -> None:
    if not any(r.decision == decision_id and r.kind == "decision" for r in decisions.rows()):
        raise DecisionNotFoundError(f"No decision {decision_id!r} in the journal")


@router.post("/journal/{decision_id}/note", status_code=HTTPStatus.NO_CONTENT)
def post_note(
    decision_id: DecisionId,
    body: NoteIn,
    decisions: Annotated[Decisions, Depends(get_decisions)],
    now_: Annotated[datetime, Depends(clock)],
) -> None:
    """Add a line to a decision; what it recorded does not change."""
    _known(decisions, decision_id)
    decisions.append(decision_id, "note", int(now_.timestamp()), {"text": body.text})


@router.post("/journal/{decision_id}/void", status_code=HTTPStatus.NO_CONTENT)
def post_void(
    decision_id: DecisionId,
    body: NoteIn,
    decisions: Annotated[Decisions, Depends(get_decisions)],
    now_: Annotated[datetime, Depends(clock)],
) -> None:
    """Mark a decision a mistake, with its reason: it stays in the list and leaves the scores."""
    _known(decisions, decision_id)
    if not decisions.append(decision_id, "void", int(now_.timestamp()), {"text": body.text}):
        raise InvalidDecisionError("This decision is already void")


# --- reading ------------------------------------------------------------------------------------


class DecisionOutcome(BaseModel):
    code: dc.Code
    both: bool = Field(description="The exit bar touched both levels (counted as the stop)")
    fill_time: int | None
    fill_price: float | None
    exit_time: int | None
    exit_price: float | None
    r: float | None = Field(description="Gross R at the fill; null: no fill, or past a level")
    known_at: int


class DecisionNote(BaseModel):
    time: int
    text: str


class JournalEntry(BaseModel):
    id: str
    decision: DecisionRecord
    outcome: DecisionOutcome | None = Field(description="Null: still open")
    notes: list[DecisionNote]
    void: DecisionNote | None
    tags: list[int] = Field(description="Its tags' ids (LP3)")


class JournalBin(BaseModel):
    count: int
    forecast: float | None = Field(description="Null: under the minimum")
    observed: float | None
    low: float | None
    high: float | None


class JournalDiagram(BaseModel):
    n: int
    brier: float | None = Field(description="Null: under the minimum")
    brier_constant: float | None
    bins: list[JournalBin]


class JournalGroup(BaseModel):
    decisions: int
    target: int
    stop: int
    neither: int
    not_filled: int
    open: int
    hit: float | None
    low: float | None
    high: float | None
    mean_r: float | None


class JournalResponse(BaseModel):
    entries: list[JournalEntry] = Field(description="Newest first")
    user: JournalDiagram = Field(description="The user's confidence on every closed decision")
    paired_user: JournalDiagram = Field(description="The user's on the decisions with DT11's")
    model: JournalDiagram = Field(description="DT11's on the same decisions")
    broke: JournalGroup = Field(description="Entered against a BLOCK or over DT4's size")
    kept: JournalGroup = Field(description="The other entered decisions")
    skipped: JournalGroup
    lessons: JournalLessons = Field(description="By tag, weekday x hour and day (LP4)")


class JournalQuery(JournalSettings, FamilyQuery):
    """Section 18's journal settings, DT1's confidence for the Wilson intervals, and the lessons'
    family test (Settings > Quant's FDR, Settings > Calculations' draws and seed)."""

    settle: bool = Field(
        default=True,
        description="False: an outcome joined now is shown, not kept (a read that writes nothing, "
        "XY7's tools)",
    )


def _outcome(
    service: BarService,
    frozen: DecisionRecord,
    now: float,
    frames: dict[tuple[str, str], tuple[BarFrame, SymbolInfo] | None],
) -> dc.Outcome | None:
    """The decision's outcome on the bars closed by now; None while it is open (or its bars
    cannot be read now)."""
    key = (frozen.symbol, frozen.interval.value)
    if key not in frames:
        start = datetime.fromtimestamp(frozen.time, UTC).date() - timedelta(days=1)
        try:
            # Raw prices: a split or a dividend later must not rescale the bars under the levels
            # (drawn at the newest bar, where adjusted and raw prices are the same). A spread
            # that falls to zero later keeps its outcome: an R needs no positive price (LP11).
            got = service.get_bars(
                frozen.symbol,
                frozen.interval,
                adjusted=False,
                start=start,
                limit=10**9,
                positive=False,
            )
            frames[key] = (got.frame, got.symbol)
        except ChartLabError:
            frames[key] = None
    found = frames[key]
    if found is None:
        return None
    frame, info = found
    frame = _closed(frame, frozen.interval, info, now)
    last = None
    if frame.session is not None:
        last = (
            flat_last(frame, info, frozen.flat_by)[1]
            if frozen.flat_by is not None and sc.supported(info)
            else sh.session_last(frame)
        )
    order = dc.Order(
        time=frozen.time,
        side=frozen.side,
        entry=frozen.entry,
        stop=frozen.stop,
        target=frozen.target,
        h=frozen.h,
        immediate=frozen.immediate,
        reference=frozen.reference,
    )
    opens = open_times(frame.time, frozen.interval, info)
    return dc.outcome(frame, opens, close_times(frame.time, frozen.interval, info), last, order)


def _group(entries: list[JournalEntry], z: float) -> JournalGroup:
    codes: list[dc.Code | None] = [None if e.outcome is None else e.outcome.code for e in entries]
    rs = [None if e.outcome is None else e.outcome.r for e in entries]
    return JournalGroup(**asdict(dc.group(codes, rs, z)))


def _zone(service: BarService, symbol: str) -> str:
    """The symbol's exchange time zone; a symbol gone from the universe reads New York's."""
    try:
        return service.resolve(symbol).timezone
    except ChartLabError:
        return str(SymbolInfo.model_fields["timezone"].default)


def _lessons(
    entries: list[JournalEntry],
    tag_ids: list[int],
    service: BarService,
    settings: JournalQuery,
    z: float,
) -> JournalLessons:
    """The lessons of the entered, not void decisions closed with an R (module docstring)."""
    rows = [
        (e, e.outcome)
        for e in entries
        if e.void is None
        and e.decision.entered
        and e.outcome is not None
        and e.outcome.r is not None
    ]
    x = np.array([o.r for _, o in rows], dtype=np.float64)
    side = {"target": 1, "stop": 0}
    hit = np.array([side.get(o.code, -1) for _, o in rows], dtype=np.int64)
    zones = {s: _zone(service, s) for s in {e.decision.symbol for e, _ in rows}}
    slots = [ls.slot(e.decision.time, zones[e.decision.symbol]) for e, _ in rows]
    members = np.array([[t in e.tags for e, _ in rows] for t in tag_ids], dtype=np.bool_)
    members = members.reshape(len(tag_ids), len(rows))
    compared = ls.compare(
        x, hit, members, settings.min_tag, z, settings.q, settings.method,
        settings.draws, settings.seed,
    )  # fmt: skip
    cells = ls.heatmap(
        np.array([d for d, _ in slots], dtype=np.int64),
        np.array([h for _, h in slots], dtype=np.int64),
        x,
        settings.min_tag,
    )
    days = ls.days(
        [ls.day_of(o.known_at, zones[e.decision.symbol]) for e, o in rows],
        x,
        [e.id for e, _ in rows],
    )
    return JournalLessons(
        decisions=len(rows),
        tags=[TagLesson(tag=t, **asdict(c)) for t, c in zip(tag_ids, compared, strict=True)],
        hours=[LessonCell(**asdict(c)) for c in cells],
        days=[LessonDay(**asdict(d)) for d in days],
    )


def _diagram(d: dc.Diagram) -> JournalDiagram:
    return JournalDiagram(
        n=d.n,
        brier=d.brier,
        brier_constant=d.brier_constant,
        bins=[JournalBin(**asdict(b)) for b in d.bins],
    )


@router.get("/journal", response_model=JournalResponse)
def get_journal(
    decisions: Annotated[Decisions, Depends(get_decisions)],
    tags: Annotated[JournalTags, Depends(get_journal_tags)],
    service: Annotated[BarService, Depends(get_bar_service)],
    now_: Annotated[datetime, Depends(clock)],
    settings: Annotated[JournalQuery, Query()],
) -> JournalResponse:
    """Every decision with its outcome (joined once closed), the calibration and the rules."""
    now = now_.timestamp()
    rows = decisions.rows()
    tagged = tags.by_decision()
    frames: dict[tuple[str, str], tuple[BarFrame, SymbolInfo] | None] = {}
    entries: list[JournalEntry] = []
    by: dict[str, list[Row]] = {}
    for r in rows:
        by.setdefault(r.decision, []).append(r)
    for row in rows:
        if row.kind != "decision":
            continue
        mine = by[row.decision]
        frozen = DecisionRecord.model_validate(row.body)
        void = next((r for r in mine if r.kind == "void"), None)
        got = next((r for r in mine if r.kind == "outcome"), None)
        outcome = None if got is None else DecisionOutcome.model_validate(got.body)
        if outcome is None and void is None:
            joined = _outcome(service, frozen, now, frames)
            if joined is not None:
                body = asdict(joined)
                if settings.settle:
                    decisions.append(row.decision, "outcome", int(now), body)  # once: never again
                outcome = DecisionOutcome.model_validate(body)
        entries.append(
            JournalEntry(
                id=row.decision,
                decision=frozen,
                outcome=outcome,
                notes=[
                    DecisionNote(time=r.wall, text=r.body["text"]) for r in mine if r.kind == "note"
                ],
                void=None if void is None else DecisionNote(time=void.wall, text=void.body["text"]),
                tags=tagged.get(row.decision, []),
            )
        )
    z = NormalDist().inv_cdf(1 - (1 - settings.confidence) / 2)
    live = [e for e in entries if e.void is None]
    scored = sorted(
        (
            dc.Scored(
                time=e.decision.time,
                known_at=e.outcome.known_at,
                user=e.decision.confidence / 100,
                model=None if e.decision.odds is None else e.decision.odds.p,
                hit=int(e.outcome.code == "target"),
            )
            for e in live
            if e.outcome is not None and e.outcome.code in ("target", "stop")
        ),
        key=lambda r: r.time,
    )
    s = dc.scores(scored, settings.bins, settings.min_bin, settings.min_brier, z)
    entered = [e for e in live if e.decision.entered]
    return JournalResponse(
        entries=entries[::-1],
        user=_diagram(s.user),
        paired_user=_diagram(s.paired_user),
        model=_diagram(s.model),
        broke=_group([e for e in entered if e.decision.broke], z),
        kept=_group([e for e in entered if not e.decision.broke], z),
        skipped=_group([e for e in live if not e.decision.entered], z),
        lessons=_lessons(entries, [t.id for t in tags.tags()], service, settings, z),
    )


# --- tags (LP3) ----------------------------------------------------------------------------------

TagName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class TagOut(BaseModel):
    id: int
    group: Group
    name: str
    uses: int = Field(description="Decisions holding it")


class TagIn(BaseModel):
    group: Group
    name: TagName
    decisions: list[DecisionId] = Field(
        default_factory=list[str], max_length=10_000, description="Its decisions (an Undo)"
    )


class TagRename(BaseModel):
    name: TagName


class DeletedTag(BaseModel):
    tag: TagOut
    decisions: list[str] = Field(description="The decisions that held it: an Undo sends them back")


class DecisionTagsIn(BaseModel):
    tags: TagIds


def _out(tag: Tag) -> TagOut:
    return TagOut(id=tag.id, group=tag.group, name=tag.name, uses=tag.uses)


def _tag(tags: JournalTags, tag_id: int) -> Tag:
    if (tag := tags.get(tag_id)) is None:
        raise TagNotFoundError(f"No tag {tag_id}")
    return tag


@router.get("/journal/tags", response_model=list[TagOut])
def get_tags(tags: Annotated[JournalTags, Depends(get_journal_tags)]) -> list[TagOut]:
    """Every tag, setup then mistake then emotion, each with the decisions holding it."""
    return [_out(t) for t in tags.tags()]


@router.post("/journal/tags", response_model=TagOut)
def post_tag(
    body: TagIn,
    tags: Annotated[JournalTags, Depends(get_journal_tags)],
    decisions: Annotated[Decisions, Depends(get_decisions)],
) -> TagOut:
    """A new tag of a group (with ``decisions``: a deleted one put back, on those still known)."""
    known = {r.decision for r in decisions.rows() if r.kind == "decision"}
    try:
        return _out(tags.create(body.group, body.name, [d for d in body.decisions if d in known]))
    except TagNameTakenError as exc:
        raise TagTakenError(f"{body.group.capitalize()} already has a tag {body.name!r}") from exc


@router.patch("/journal/tags/{tag_id}", response_model=TagOut)
def patch_tag(
    tag_id: int, body: TagRename, tags: Annotated[JournalTags, Depends(get_journal_tags)]
) -> TagOut:
    """Rename a tag; the decisions holding it keep it."""
    old = _tag(tags, tag_id)
    try:
        tags.rename(tag_id, body.name)
    except TagNameTakenError as exc:
        raise TagTakenError(f"{old.group.capitalize()} already has a tag {body.name!r}") from exc
    return _out(_tag(tags, tag_id))


@router.delete("/journal/tags/{tag_id}", response_model=DeletedTag)
def delete_tag(tag_id: int, tags: Annotated[JournalTags, Depends(get_journal_tags)]) -> DeletedTag:
    """Delete a tag and its links; the answer is what an Undo sends back."""
    old = _tag(tags, tag_id)
    held = tags.delete(tag_id) or []
    return DeletedTag(tag=_out(old), decisions=held)


@router.put("/journal/{decision_id}/tags", status_code=HTTPStatus.NO_CONTENT)
def put_decision_tags(
    decision_id: DecisionId,
    body: DecisionTagsIn,
    decisions: Annotated[Decisions, Depends(get_decisions)],
    tags: Annotated[JournalTags, Depends(get_journal_tags)],
) -> None:
    """A decision's tags are now these (a void one too); what it recorded does not change."""
    _known(decisions, decision_id)
    tags.set_for(decision_id, _check_tags(tags, body.tags))
