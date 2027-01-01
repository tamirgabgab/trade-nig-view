"""The live accounts on the real clock (AG2, ADR 0090): ``AgentService``, a thread like the alerts'.

Every ``poll_s`` seconds (Settings > Agents, 30 by default), and on **Update now**, one **step**
(one at a time):

* **Each account** not retired runs (``app.api.agents.advance``) when a decision bar of one of
  its models (each by its own profile) has closed by its cursor (now minus its profile's wait,
  ``app.agent.accounts``) since its last run: the new orders and fills go to its journal, nothing
  twice (a restart reads the journal). A paused or stopped account runs too: its exits go on. An
  account whose first session has no closed bar yet waits.
* **Each profile's board** (the Recommendations tab's) is made again when a decision bar closed
  since the stored one, on the profile's account's model (none: its newest), sized on the
  account's dollars (none: Settings > Agents' board capital, 100,000), with Settings > Agents'
  count, target volatility and limits; a change of its tickets (a symbol in or out, an action
  changed) is a note. A stored board whose model is no longer the one read is not served.
* **Notes** (the toasts and browser notifications): an account's orders and fills, one note an
  account a step; its kill switch and each daily loss stop (AG4), a note each; a board's change.
  Decisions written after the open they were for (the app was closed) make one summary for all
  the accounts, not a note each. Problems are logged, not noted.
* **A trend portfolio's account** (BT4) runs from the last close before its first session, once
  every asset has that session's bar (one missing: a note, and it waits; the days its assets
  share are its days).
* **Each account's reconciliation** (AG3, ``app.api.agents.reconcile``), the thread's after its
  step (not Update now's), once a session has closed since its last and ``FINAL_S`` has passed
  (the day's bars are final): a retired account's too, once, to its end. No note: its tab
  counts what is unexplained.
* **Each account's band** (AG5, ``app.api.evaluation.band_state``), at the same moment: a note
  when its record goes below its expectation band, and one when it comes back (answer 84); the
  last state of each is kept (``BANDS``), so a restart notes nothing twice.
* **Each account's stop rule** (BT4, ADR 0265), on that same check: below the band, from 60
  sessions on, a live account with the rule is paused (a journal row, and a note). Resumed, it is
  not paused again until its record was back inside the band (``fired``, kept with the states).
"""

from __future__ import annotations

import contextlib
import logging
import sys
import threading
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from typing import Literal, cast

import numpy as np
from pydantic import BaseModel, Field

from app.api.agents import Advanced, Desk, advance, reconcile, started_of
from app.api.evaluation import band_state
from app.api.recommendations import BoardOut, get_recommendations, models_of
from app.backtest.leaderboard import midnight
from app.backtest.market import close_times
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.runs import TooFewBarsError
from app.data.providers.base import ProviderError
from app.data.trading_calendar import nyse_hours
from app.display import fmt
from app.errors import ChartLabError
from app.models.agents import POLL_S
from app.models.bars import ENDED, Interval
from app.models.settings import Agents
from app.pulse import Pulse, words
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

from .accounts import (
    BELOW_BAND,
    FINAL_S,
    cursor_now,
    late,
    rule_since,
    sessions_since,
    status_of,
    wait_of,
)
from .definition import AgentDefinition
from .journal import JournalChangedError, JournalRow
from .reconcile import Report
from .trend import TrendState, answered, infos_of, last_close, session_of, stored

logger = logging.getLogger(__name__)

KEPT = 200  # the newest notes kept
SHOWN = 3  # an account's events named in its note; the rest counted
DOCUMENT = "notes"
BANDS = "bands"  # each account's last band state (AG5), and those their stop rule paused (BT4)
WAITS_S = 3600  # a trend account waits this long for an asset's bar before its note


class Note(BaseModel):
    seq: int
    wall: str = Field(description="When it was made (UTC, ISO 8601)")
    kind: Literal["account", "board", "summary"]
    profile: ProfileId | None = None
    account: str | None = Field(default=None, description="The account's id")
    title: str
    body: str


class Notes(BaseModel):
    seq: int = 0
    log: list[Note] = Field(default_factory=list[Note])


class StoredBoard(BaseModel):
    made_at: str = Field(description="When the service made it (UTC, ISO 8601)")
    board: BoardOut


class StepOut(BaseModel):
    accounts: int = Field(description="Accounts that ran")
    boards: int = Field(description="Boards made again")
    notes: int = Field(description="Notes made")


def describe(row: JournalRow) -> str:
    """An order or a fill in words: "buy AAPL at the next open (signal)"."""
    symbol, reason = row.symbol or "", f" ({row.reason})" if row.reason else ""
    if row.action in ("buy", "sell"):  # a trend portfolio's: a part of a position (BT4)
        done = {"buy": "bought", "sell": "sold"}[row.action]
        shares = [cast(float, (row.detail or {}).get(k, 0.0)) for k in ("from_pct", "to_pct")]
        moved = " to ".join(fmt(x, "percent") for x in shares)
        if row.kind == "fill":
            return f"{done} {symbol} at {fmt(row.price, 'price')}, {moved} of the account"
        return f"{row.action} {symbol} at the next open, {moved} of the account"
    if row.kind == "fill":
        long = row.side == 1
        verb = ("bought" if long else "sold short") if row.action == "entry" else None
        verb = verb or ("sold" if long else "bought back")
        whole = row.units is not None and row.units == int(row.units)
        count = fmt(row.units, "count") if whole else fmt(row.units, "quantity", crypto=True)
        units = f"{count} " if row.units else ""
        return f"{verb} {units}{symbol} at {fmt(row.price, 'price')}{reason}"
    side = {1: "buy", -1: "sell short", 0: "close"}.get(row.side or 0, "")
    what = {
        "open": side,
        "close": "close",
        "reverse": f"reverse to {'long' if row.side == 1 else 'short'}",
        "cancel": "cancel the order on",
        "expire": "the order expired on",
    }.get(row.action or "", row.action or "")
    order = (row.detail or {}).get("order")
    priced = (
        f" by a {order} at {fmt(row.price, 'price')}" if order and row.price is not None else ""
    )
    when = " at the next open" if row.action in ("open", "close", "reverse") and not priced else ""
    return f"{what} {symbol}{priced}{when}{reason}"


def _tickets(board: BoardOut) -> dict[str, str]:
    return {t.symbol: t.action for t in board.tickets}


def board_change(before: BoardOut, after: BoardOut) -> str | None:
    """The change of the tickets in words; None: the same symbols and actions."""
    old, new = _tickets(before), _tickets(after)
    if old == new:
        return None
    parts = [
        ("In", [f"{s} ({a})" for s, a in new.items() if s not in old]),
        ("Out", [s for s in old if s not in new]),
        ("Now", [f"{s} {a}" for s, a in new.items() if s in old and old[s] != a]),
    ]
    return ". ".join(f"{label}: {', '.join(names)}" for label, names in parts if names) + "."


class AgentService:
    """The accounts' steps and their notes (module docstring); thread-safe."""

    def __init__(
        self,
        desk: Desk,
        notes: DocumentStore,
        boards: DocumentStore,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        agents: Callable[[], Agents] = Agents,
        thread: bool = True,
        noted: Callable[[Sequence[Note]], None] = lambda _: None,
    ) -> None:
        self._desk, self._notes, self._boards, self._clock = desk, notes, boards, clock
        self._noted = noted  # each new note, for the notification centre (UT4)
        self._agents = agents
        self.lock = threading.Lock()  # one step, or one account's start (POST /accounts), at a time
        self._stop = threading.Event()
        self._reconciled: dict[str, int] = {}  # each account: nothing due up to here
        self._waiting: dict[str, int] = {}  # each trend account: the close it was noted to wait at
        self._thread: threading.Thread | None = None
        self.pulse = Pulse()
        self.stuck: dict[str, str] = {}  # what the last step could not run, and why
        if thread:
            self._thread = threading.Thread(target=self._loop, name="agents", daemon=True)
            self._thread.start()

    # ------------------------------------------------------------------ the API's side

    def notes(self, since: int = 0) -> Notes:
        """The notes after ``since`` (the newest ``KEPT`` at most)."""
        _, held = self._read_notes()
        return held.model_copy(update={"log": [n for n in held.log if n.seq > since]})

    def board(self, profile: ProfileId) -> StoredBoard | None:
        """The profile's board as a step made it, while its model is still the one a step reads
        (a model saved since, or deleted: none, until the next step makes it again)."""
        found = self._boards.get(profile.value)
        stored = None if found is None else StoredBoard.model_validate(found[1])
        return (
            stored if stored is not None and stored.board.model == self._read(profile)[0] else None
        )

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def step(self) -> StepOut:
        """Run every account and board that is due (module docstring)."""
        with self.lock:
            now = self._clock()
            notes: list[Note] = []
            ran, late_rows = self._accounts(now, notes)
            boards = self._boards_due(now, notes)
            if late_rows:
                notes.append(_summary(late_rows))
            self._add(notes, now)
            return StepOut(accounts=ran, boards=boards, notes=len(notes))

    # ------------------------------------------------------------------ the thread's side

    def _poll_s(self) -> float:
        """Settings' step; the app's if they cannot be read now (a locked app.db must not end
        the thread)."""
        try:
            return self._agents().poll_s
        except Exception:
            logger.exception("The accounts' step could not read Settings")
            return POLL_S

    def _loop(self) -> None:
        self.pulse.begin()
        while not self._stop.wait(self._poll_s()):
            error: str | None = None
            for work in (self.step, self.reconcile_due):
                try:
                    work()
                except Exception as exc:
                    logger.exception("The accounts' %s failed", work.__name__)
                    error = error or words(exc)
            stuck = "; ".join(f"{name}: {why}" for name, why in self.stuck.items())
            self.pulse.end(error or stuck or None)

    def _live(self) -> list[tuple[str, str, AgentDefinition, list[JournalRow], list[ProfileId]]]:
        """(id, name, definition, journal, each strategy's profile) of each account not retired,
        oldest first."""
        out: list[tuple[str, str, AgentDefinition, list[JournalRow], list[ProfileId]]] = []
        for agent_id, _, _, document in sorted(self._desk.store.list(), key=lambda r: r[0]):
            definition = AgentDefinition.model_validate(document["definition"])
            started = started_of(document)
            if definition.account is None or started is None:
                continue
            rows = self._desk.journal.rows(agent_id)
            if status_of(rows) != "retired":
                profiles = [f.strategy.profile for f in started.strategies]
                out.append((agent_id, str(document["name"]), definition, rows, profiles))
        return out

    def running(self, model: str) -> str | None:
        """The name of an account not retired that trades the saved ``model`` (None: none does)."""
        return next(
            (
                name
                for _, name, d, _, _ in self._live()
                if model in {s.strategy for s in d.strategies}
            ),
            None,
        )

    def _accounts(
        self, now: datetime, notes: list[Note]
    ) -> tuple[int, dict[str, list[JournalRow]]]:
        ran, behind = 0, dict[str, list[JournalRow]]()
        stuck: dict[str, str] = {}
        for account in self._live():
            try:
                done = self._advance(*account, now, notes)
            except (ChartLabError, ValueError) as e:
                if not isinstance(e, JournalChangedError):  # Update now ran it meanwhile
                    logger.warning("Account %s did not run: %s", account[1], e)
                    stuck[account[1]] = words(e)
                continue
            except Exception as e:  # its own: the accounts after it run
                logger.exception("Account %s did not run", account[1])
                stuck[account[1]] = words(e)
                continue
            if done is None:
                continue
            ran += 1
            agent_id, name, definition, rows, _ = account
            appended = done.appended
            if any(r.kind == "version" for r in appended):
                # A new formula decided the past again: its card says so, not a note (ADR 0332).
                last = max(r.known_at or 0 for r in rows if r.kind == "run")
                appended = [r for r in appended if r.kind == "kill" or (r.known_at or 0) > last]
            events = [r for r in appended if r.kind in ("order", "fill")]
            fresh = [r for r in events if not late(r, now)]
            if len(fresh) < len(events):
                behind[name] = [r for r in events if late(r, now)]
            if fresh:
                notes.append(_account_note(agent_id, name, definition.profile, fresh))
            notes += [
                _stop_note(agent_id, name, definition.profile, r)
                for r in appended
                if r.kind == "kill" or r.action == "stop"
            ]
        self.stuck = stuck
        return ran, behind

    def _advance(
        self,
        agent_id: str,
        name: str,
        definition: AgentDefinition,
        rows: list[JournalRow],
        profiles: list[ProfileId],
        now: datetime,
        notes: list[Note],
    ) -> Advanced | None:
        """One account's run up to now; None: no bar of its models closed since its last."""
        last = max((r.known_at or 0 for r in rows if r.kind == "run"), default=None)
        since = _midnight(definition.start) if last is None else last
        cursor = cursor_now(definition.profile, now)
        if definition.trend is not None:
            due = [self._trend_due(agent_id, name, definition, last, cursor, notes)]
        else:
            due = [
                self._closed(s.symbols, p, since, cursor)
                for s, p in zip(definition.strategies, profiles, strict=True)
            ]  # each refreshes its symbols' bars
        if not any(due):
            return None
        try:
            done = advance(self._desk, agent_id, None, now)
        except TooFewBarsError:  # its first session has no closed bar yet
            return None
        if done.ran.trend is not None:
            notes += _ended_note(agent_id, name, definition.profile, done.ran.trend, last)
        return done

    def reconcile_due(self) -> int:
        """Reconcile each account due (module docstring): the thread's, after its step, outside
        the lock (Update now never waits on it). One that fails is logged and waits for the next
        session (Reconcile now runs it at once)."""
        now = self._clock()
        made = 0
        for agent_id, _, _, document in sorted(self._desk.store.list(), key=lambda r: r[0]):
            try:
                made += self._reconcile(agent_id, document, now)
            except Exception:  # its own: the accounts after it are judged
                logger.exception("Account %s was not judged", document["name"])
        return made

    def _reconcile(self, agent_id: str, document: Document, now: datetime) -> int:
        """One account's report and band when a session closed since they were read; the number
        of reports made."""
        definition = AgentDefinition.model_validate(document["definition"])
        reach = int(now.timestamp()) - FINAL_S
        done, made = self._reconciled.get(agent_id), 0
        if definition.account is None or (done is not None and not _session_closed(done, reach)):
            return 0  # nothing can be due: its journal is not read
        rows = self._desk.journal.rows(agent_id)
        runs = [r.known_at or 0 for r in rows if r.kind == "run"]
        if not runs:
            return 0
        if done is None:
            held = self._desk.journal.report(agent_id)
            done = -1 if held is None else Report.model_validate_json(held).cursor
        upto = min(max(runs), reach)
        # Nothing due up to ``upto`` from here, failed or not; a retired account never runs again.
        self._reconciled[agent_id] = sys.maxsize if status_of(rows) == "retired" else upto
        if _session_closed(max(done, _midnight(definition.start)), upto):
            if definition.trend is None:  # its bars are final when it decides
                try:
                    reconcile(self._desk, agent_id, now)
                    made = 1
                except (ChartLabError, ProviderError, ValueError) as e:
                    logger.warning("Account %s was not reconciled: %s", document["name"], e)
                except Exception:  # its band is judged all the same
                    logger.exception("Account %s was not reconciled", document["name"])
            notes = self._band(agent_id, str(document["name"]), definition, now)
            with self.lock:
                self._add(notes, now)
        return made

    def _band(  # noqa: PLR0911 - one state, one note
        self, agent_id: str, name: str, definition: AgentDefinition, now: datetime
    ) -> list[Note]:
        """The stop rule, and a note when the account's record crossed below its band or came
        back (module docstring)."""
        try:
            state = band_state(self._desk, agent_id, now).state
        except (ChartLabError, ProviderError, ValueError) as e:
            logger.warning("The band of %s was not checked: %s", name, e)
            return []
        if state is None:
            return []
        found = self._notes.get(BANDS)
        revision, document = (0, {}) if found is None else found[:2]
        held = cast("dict[str, str]", document.get("state") or {})
        fired = cast("list[str]", document.get("fired") or [])
        before, was_fired = held.get(agent_id), agent_id in fired
        paused = False
        if state != "below":
            fired = [a for a in fired if a != agent_id]
        elif not was_fired and self._stop_rule(agent_id, definition, now):
            fired, paused = [*fired, agent_id], True
        if state == before and was_fired == (agent_id in fired):
            return []
        self._notes.put(
            BANDS,
            revision,
            {"schema_version": SCHEMA_VERSION, "state": held | {agent_id: state}, "fired": fired},
        )
        profile = definition.profile
        if paused:
            body = (
                "Its record is below the band its models' records expected, the rule set for it: "
                "what it had decided at this close still fills at the next open, and after that it "
                "only sells. Resume it or retire it in Agents."
            )
            return [_note("account", f"{name}: paused by its stop rule", body, profile, agent_id)]
        if state == before:
            return []
        if state == "below":
            body = (
                "Its record went below the band its models' records expected: an edge that may "
                "be gone. The Track record tab shows how far."
            )
            return [_note("account", f"{name}: below its band", body, profile, agent_id)]
        if before == "below":
            inside = state == "inside"
            where = "back inside" if inside else "now above"
            body = f"Its record is {where} the band its models' records expected."
            title = f"{name}: {'back in' if inside else 'above'} its band"
            return [_note("account", title, body, profile, agent_id)]
        return []

    def _stop_rule(self, agent_id: str, definition: AgentDefinition, now: datetime) -> bool:
        """Pause the account when it is live and has the rule; whether it did."""
        journal = self._desk.journal
        cursor = cursor_now(definition.profile, now)
        with self.lock:  # not between a step's read of the journal and its write
            for _ in range(3):
                rows = journal.rows(agent_id)
                if rule_since(definition, rows) is None or status_of(rows) != "live":
                    return False
                detail: dict[str, object] = {"sessions": sessions_since(definition.start, cursor)}
                row = JournalRow(
                    kind="pause", known_at=cursor, wall=_wall(now), reason=BELOW_BAND, detail=detail
                )
                with contextlib.suppress(JournalChangedError):  # the user's Pause, meanwhile
                    journal.append(agent_id, [row], len(rows))
                    return True
        return False

    def _boards_due(self, now: datetime, notes: list[Note]) -> int:
        made = 0
        for profile in ProfileId:
            model, symbols, capital = self._read(profile)
            stored = self.board(profile)
            cursor = cursor_now(profile, now)
            since = -1 if stored is None else stored.board.cursor
            if not symbols or not self._closed(symbols, profile, since, cursor):
                continue
            try:
                board = get_recommendations(
                    profile,
                    self._desk.strategies,
                    self._desk.service,
                    self._desk.files,
                    self._desk.profiles,
                    datetime.fromtimestamp(cursor, UTC),
                    model=model,
                    capital=capital,
                    agents=self._agents(),
                )
            except (ChartLabError, ValueError) as e:
                logger.warning("The %s board was not made: %s", profile.value, e)
                if not isinstance(e, TooFewBarsError):  # a new symbol: its bars come
                    self.stuck[f"The {PROFILES[profile].label} board"] = words(e)
                continue
            found = self._boards.get(profile.value)
            # A ticket's meta-label line is the API's (AG6): the stored board is as before it.
            document = StoredBoard(made_at=_wall(now), board=board).model_dump(
                mode="json", exclude={"board": {"tickets": {"__all__": {"filter"}}}}
            )
            self._boards.put(profile.value, 0 if found is None else found[0], document)
            made += 1
            change = None if stored is None else board_change(stored.board, board)
            if change is not None:
                label = PROFILES[profile].label
                notes.append(_note("board", f"{label} recommendations changed", change, profile))
        return made

    def _read(self, profile: ProfileId) -> tuple[str | None, list[str], float]:
        """The model a profile's board reads (its account's, else its newest saved), its symbols
        and the dollars a board is sized on (the account's)."""
        account = next(
            (
                d
                for _, _, d, _, _ in self._live()
                if d.profile == profile and d.account is not None and not d.account.portfolio
            ),
            None,
        )
        models = models_of(self._desk.strategies, profile)
        name = account.strategies[0].strategy if account else next(iter(models), None)
        found = None if name is None else models.get(name)
        symbols = [] if found is None else list(found[1].symbols)
        board = self._agents().board_capital
        return name, symbols, board if account is None else account.settings.capital

    def _closed(self, symbols: Sequence[str], profile: ProfileId, since: int, cursor: int) -> bool:
        """Whether a decision bar of the first symbol closed in (``since``, ``cursor``]; if so,
        every symbol's bars are downloaded again unless fetched after it was final (its close
        plus the profile's wait): the cache keeps 1h and daily bars up to 15 minutes."""
        interval: Interval = PROFILES[profile].decision_intervals[0]
        service = self._desk.service
        try:
            bars = service.get_bars(symbols[0], interval, limit=3)
            closes = close_times(bars.frame.time, interval, bars.symbol)
            due = closes[(closes > since) & (closes <= cursor)]
            if not len(due):
                return False
            final = float(due[-1]) + wait_of(profile)
            for symbol in symbols:
                service.history(service.resolve(symbol), interval.base, fresh_after=final)
        except (ChartLabError, ValueError) as e:
            logger.warning("No %s bars of %s to check: %s", interval, ", ".join(symbols), e)
            return False
        return True

    def _trend_due(
        self,
        agent_id: str,
        name: str,
        definition: AgentDefinition,
        last: int | None,
        cursor: int,
        notes: list[Note],
    ) -> bool:
        """Whether a session closed since a trend portfolio's ``last`` run (none yet: since the
        close before its start, which decides its opening purchases) and every asset has its bar,
        or stopped trading (``app.agent.trend``); each one's bars are downloaded again as
        ``_closed`` does."""
        service, behind, ended = self._desk.service, list[str](), 0
        try:
            infos, gone = infos_of(service, definition.symbols)
            newest = last_close(infos[0], cursor)
            opening = last_close(infos[0], _midnight(definition.start))
            if newest < opening or (last is not None and newest <= last):
                return False
        except (ChartLabError, ValueError) as e:
            logger.warning("The bars of %s could not be checked: %s", name, e)
            return False
        for info in infos:
            try:
                if info.symbol in gone:
                    bars = stored(service, info)
                else:
                    final = float(newest + wait_of(definition.profile))
                    service.history(info, Interval.D1, fresh_after=final)
                    bars = service.get_bars(info.symbol, Interval.D1, limit=3)
            except (ChartLabError, ValueError) as e:  # none of its bars can be read
                logger.warning("The bars of %s could not be checked: %s", name, e)
                behind.append(info.symbol)
                continue
            times = bars.frame.time
            if newest in close_times(times, Interval.D1, info):
                continue
            # A wrong empty answer is put right by the next one: the account is run from its
            # start again.
            asked = min(midnight(newest), answered(service, info, gone))
            if len(times) and asked - int(times[-1]) > ENDED:
                ended += 1
            else:
                behind.append(info.symbol)
        if behind and self._waiting.get(agent_id) != newest and cursor - newest > WAITS_S:
            self._waiting[agent_id] = newest
            more = " and more" if len(behind) > SHOWN else ""
            body = (
                f"No bar of {datetime.fromtimestamp(newest, UTC):%Y-%m-%d} for "
                f"{', '.join(behind[:SHOWN])}{more} yet: it decides nothing until every asset "
                "has it."
            )
            title = f"{name}: waits for an asset"
            notes.append(_note("account", title, body, definition.profile, agent_id))
        return not behind and ended < len(infos)  # all of them: the bars, not the assets

    def _read_notes(self) -> tuple[int, Notes]:
        found = self._notes.get(DOCUMENT)
        return (0, Notes()) if found is None else (found[0], Notes.model_validate(found[1]))

    def _add(self, notes: Sequence[Note], now: datetime) -> None:
        if not notes:
            return
        revision, held = self._read_notes()
        seq, log = held.seq, list(held.log)
        for n in notes:
            seq += 1
            log.append(n.model_copy(update={"seq": seq, "wall": _wall(now)}))
        stored = Notes(seq=seq, log=log[-KEPT:])
        self._notes.put(DOCUMENT, revision, stored.model_dump(mode="json"))
        self._noted(log[-len(notes) :])


def _wall(now: datetime) -> str:
    return now.astimezone(UTC).isoformat(timespec="seconds")


def _midnight(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()) - 1


def _session_closed(after: int, upto: int) -> bool:
    """Whether an NYSE session closed in (``after``, ``upto``]."""
    _, _, closes = nyse_hours()
    i = int(np.searchsorted(closes, upto, side="right"))
    return i > 0 and int(closes[i - 1]) > after


def _note(
    kind: Literal["account", "board", "summary"],
    title: str,
    body: str,
    profile: ProfileId | None = None,
    account: str | None = None,
) -> Note:
    return Note(seq=0, wall="", kind=kind, profile=profile, account=account, title=title, body=body)


def _counted(rows: Sequence[JournalRow]) -> str:
    orders = sum(r.kind == "order" for r in rows)
    fills = len(rows) - orders
    words = [
        f"{n} {w}{'' if n == 1 else 's'}" for n, w in ((orders, "order"), (fills, "fill")) if n
    ]
    return " and ".join(words)


def _account_note(agent_id: str, name: str, profile: ProfileId, rows: Sequence[JournalRow]) -> Note:
    named = [describe(r) for r in rows[:SHOWN]]
    more = len(rows) - SHOWN
    body = "; ".join(named) + (f"; and {more} more" if more > 0 else "")
    return _note(
        "account", f"{name}: {_counted(rows)}", body[:1].upper() + body[1:], profile, agent_id
    )


def _ended_note(
    agent_id: str, name: str, profile: ProfileId, trend: TrendState, last: int | None
) -> list[Note]:
    """The assets that stopped trading since the ``last`` run (none yet: all that did)."""
    seen = date.min if last is None else session_of(trend.legs[0].info, last)
    fresh = [
        f"{x.info.symbol} (last bar {x.ended})"
        for x in trend.legs
        if x.ended is not None and seen <= x.ended
    ]
    if not fresh:
        return []
    body = (
        f"No bar for over ten days of {', '.join(fresh)}. What is held of it is sold at its last "
        "price at the next rebalance, and the account goes on with the others."
    )
    return [_note("account", f"{name}: an asset stopped trading", body, profile, agent_id)]


def _stop_note(agent_id: str, name: str, profile: ProfileId, row: JournalRow) -> Note:
    """The kill switch, or a daily loss stop (AG4)."""
    detail = row.detail or {}
    if row.kind == "kill":
        down = float(cast(float, detail.get("drawdown_pct", 0.0)))
        # Its close may be long past: the app was closed, or a new formula found it (ADR 0332).
        day = datetime.fromtimestamp((row.known_at or 0) - 1, UTC).date()
        body = (
            f"Down {fmt(-down, 'percent')} from its peak at a close of {day}: each holding is sold "
            "at its next open after that, and the account stops for good. "
            "Reset starts a new account."
        )
        return _note("account", f"{name}: kill switch", body, profile, agent_id)
    change = float(cast(float, detail.get("change_pct", 0.0)))
    body = (
        f"Down {fmt(-change, 'percent')} since the last session's close: no new entry until "
        "the next."
    )
    return _note("account", f"{name}: daily loss stop", body, profile, agent_id)


def _summary(behind: dict[str, list[JournalRow]]) -> Note:
    """One note for all the decisions taken late (the app was closed)."""
    each = "; ".join(f"{name}: {_counted(rows)}" for name, rows in behind.items())
    body = f"{each}. Taken late, at the start: the details are in each account's journal."
    return _note("summary", "While ChartLab was closed", body)
