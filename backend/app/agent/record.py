r"""A saved model's record (AG5, ADR 0095): the daily returns its expectation band is drawn from.

**What it is.** The model's family walked forward again, on the same symbols, windows and costs
as its leaderboard run up to its holdout (``app.backtest.leaderboard.walk``; no trial is counted
again), and the saved model run on the holdout (``on_holdout``): each symbol's out-of-sample
windows stitched, then its holdout. Each symbol's equity :math:`V_s` is read at the last bar of
each session (its day, ``bar_days``) and turned into a daily return
:math:`r_s(d) = V_s(d) / V_s(d^-) - 1` (the first day's from the capital). The model's return of a
day is the mean of the symbols' that have one: the account's sleeves at :math:`1/N` each,
rebalanced each day (answer 77). The holdout's days follow the out-of-sample ones.

**How it is walked.** A model saved from AG5 on keeps how its family was walked (``WalkOf``). One
saved before: the leaderboard's run of its profile when it is the one the model came from (the
same last day and holdout), else the profile's default choices (``DEFAULTS``) to its holdout; the
record says it is then not exact (answer 80). A walk again reads the bars as they are now: a
dividend since adjusts them, so it is close to the leaderboard's, not equal.

**When.** Once a model, the first time a band asks for it, in one background thread
(``Records``); stored (``DocumentStore("model_records")``) for good (a failure is tried again an
hour later). The model's own numbers never move.
"""

from __future__ import annotations

import hashlib
import json
import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal, cast

import numpy as np
from pydantic import BaseModel, Field

from app.api.backtest import engine_settings
from app.api.leaderboard import DEFAULTS, LeaderboardConfig, families, listings_of
from app.api.strategies import SavedModel
from app.backtest import leaderboard as lb
from app.backtest.engine import Settings
from app.backtest.families import SIDE_LABELS, Side
from app.backtest.metrics import above
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.signals import bar_days
from app.backtest.strategy import RulesStrategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.bars import FloatArray, IntArray, Interval
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

logger = logging.getLogger(__name__)

RETRY_S = 3600.0  # a failure is tried again after this: bars that could not load may load later


class ModelRecord(BaseModel):
    days: list[int] = Field(description="Each return's day (days since 1970-01-01)")
    returns: list[float] = Field(
        description="The model's daily returns, out of sample then holdout"
    )
    holdout_from: date
    exact: bool = Field(
        description="Walked as its leaderboard run was (else its profile's defaults)"
    )
    interest: list[float] = Field(
        default_factory=list[float],
        description="What idle cash earned each day (BT1); empty: nothing",
    )

    def excess(self) -> list[float]:
        """The daily returns above the interest: what a Sharpe reads."""
        if not self.interest:
            return self.returns
        return above(np.asarray(self.returns), np.asarray(self.interest)).tolist()


class RecordState(BaseModel):
    status: Literal["ready", "computing", "failed"]
    record: ModelRecord | None = None
    note: str | None = Field(default=None, description="Why it failed")


def daily(days: IntArray, equity: FloatArray, capital: float) -> dict[int, float]:
    """Each day's return of ``equity`` from its last bar of the day before (the first: from
    ``capital``)."""
    if len(equity) == 0:
        return {}
    last = np.flatnonzero(np.append(np.diff(days) != 0, True))
    values = equity[last]
    before = np.concatenate(([capital], values[:-1]))
    return dict(zip(days[last].tolist(), (values / before - 1).tolist(), strict=True))


def combined(symbols: list[dict[int, float]]) -> tuple[list[int], list[float]]:
    """The mean of the symbols' returns of each day that has one."""
    by_day: dict[int, list[float]] = {}
    for one in symbols:
        for d, r in one.items():
            by_day.setdefault(d, []).append(r)
    days = sorted(by_day)
    return days, [float(np.mean(by_day[d])) for d in days]


def _walk_of(
    name: str, model: SavedModel, strategy: RulesStrategy, leaderboard: DocumentStore
) -> tuple[str, list[str], LeaderboardConfig, int, bool]:
    """(family id, symbols, config, holdout, exact) of ``model`` (module docstring)."""
    profile = ProfileId(strategy.profile)
    if model.walk is not None:
        w = model.walk
        return w.family, w.symbols, LeaderboardConfig.model_validate(w.config), w.holdout, True
    evidence = model.evidence
    if evidence is None or model.holdout_from is None:
        raise ChartLabError(f"{name} was saved before AG1b: save it again from the leaderboard")
    found = next(
        (
            f.id
            for f in families(leaderboard, profile)
            if f"{f.name}, {SIDE_LABELS[cast('Side', evidence.side)]}" == evidence.family
        ),
        None,
    )
    if found is None:
        raise ChartLabError(f"{name}'s family ({evidence.family}) is no longer known")
    held = leaderboard.get(profile.value)
    document = None if held is None else held[1]
    if document is not None:
        holdout = int(cast("int", document.get("holdout_ts") or 0))
        if (
            str(document.get("until")) == model.data_until.isoformat()
            and lb.day_of(holdout) == model.holdout_from
        ):
            config = LeaderboardConfig.model_validate(document["config"])
            symbols = cast("list[str] | None", document.get("loaded")) or config.symbols
            return found, symbols, config, holdout, True
    config = DEFAULTS[profile]
    start = int(datetime.combine(model.holdout_from, datetime.min.time(), UTC).timestamp())
    return found, config.symbols, config, start, False


@dataclass(frozen=True, slots=True, eq=False)
class ModelWalk:
    """A saved model's family walked again to its holdout, then the model on it (module
    docstring): what its record (AG5) and its filter (AG6) are made from."""

    profile: ProfileId
    interval: Interval
    listings: list[lb.Listing]
    settings: Settings
    config: LeaderboardConfig
    holdout: int
    walked: lb.Walked
    held: list[lb.Held]
    exact: bool


def walk_model(
    name: str,
    strategies: DocumentStore,
    leaderboard: DocumentStore,
    service: BarService,
    profiles: SpreadProfiles,
) -> ModelWalk:
    """``name``'s walk (module docstring)."""
    found = strategies.get(name)
    if found is None or found[1].get("model") is None:
        raise ChartLabError(f"{name} is not a saved leaderboard model")
    strategy = RulesStrategy.model_validate(found[1]["strategy"])
    model = SavedModel.model_validate(found[1]["model"])
    family_id, symbols, config, holdout, exact = _walk_of(name, model, strategy, leaderboard)
    profile = ProfileId(strategy.profile)
    family = next((f for f in families(leaderboard, profile) if f.id == family_id), None)
    if family is None:
        raise ChartLabError(f"{name}'s family ({family_id}) is no longer known")
    listings, _ = listings_of(profile, symbols, model.data_until, service)
    if not listings:
        raise ChartLabError(f"No bars of {', '.join(symbols)} could be loaded")
    prof = PROFILES[profile]
    interval: Interval = listings[0].source.interval
    settings = engine_settings(config.settings, prof, profiles)
    side = cast("Side", model.evidence.side if model.evidence is not None else "long")
    walked = lb.walk(
        list(family.points(side)),
        listings,
        prof,
        interval,
        settings,
        holdout,
        config.in_sample_years,
        config.out_of_sample_years,
        key=lambda s: s.model_dump_json(),
    )
    held = lb.on_holdout(strategy, listings, prof, interval, settings, holdout)
    return ModelWalk(profile, interval, listings, settings, config, holdout, walked, held, exact)


#: Each symbol's equity as the record reads it: (symbol, its first bar, the equity from it).
Adjust = Callable[[str, int, FloatArray], FloatArray]


def record_of(
    walk: ModelWalk, oos: Adjust | None = None, held: Adjust | None = None
) -> ModelRecord:
    """The walk's daily returns (module docstring); ``oos``, ``held``: each symbol's equity as
    read (AG6: a filter's trades passed on made flat)."""
    capital, interval = walk.settings.capital, walk.interval
    by_symbol = {x.info.symbol: x for x in walk.listings}

    def each(
        curves: list[tuple[str, int, FloatArray]], adjust: Adjust | None, first: float = capital
    ) -> list[dict[int, float]]:
        out: list[dict[int, float]] = []
        for symbol, start, equity in curves:
            days = bar_days(by_symbol[symbol].frame, interval)[start : start + len(equity)]
            out.append(
                daily(days, equity if adjust is None else adjust(symbol, start, equity), first)
            )
        return out

    oos_days, oos_returns = combined(
        each(
            [(r.info.symbol, r.start, r.equity) for r in walk.walked.runs if r.equity is not None],
            oos,
        )
    )
    hold_days, hold = combined(
        each([(h.info.symbol, h.start, h.equity) for h in walk.held if h.equity is not None], held)
    )
    # What idle cash earned on the same days, symbol by symbol (from 1, not from the capital).
    idle = [(r.info.symbol, r.start, r.idle) for r in walk.walked.runs if r.idle is not None]
    idle_held = [(h.info.symbol, h.start, h.idle) for h in walk.held if h.idle is not None]
    oos_interest = combined(each(idle, None, 1.0))[1]
    hold_interest = combined(each(idle_held, None, 1.0))[1]
    first = lb.day_of(walk.holdout)
    cut = (first - date(1970, 1, 1)).days
    keep = [i for i, d in enumerate(oos_days) if d < cut]
    return ModelRecord(
        days=[oos_days[i] for i in keep] + hold_days,
        returns=[oos_returns[i] for i in keep] + hold,
        holdout_from=first,
        exact=walk.exact,
        interest=[oos_interest[i] for i in keep] + hold_interest if oos_interest else [],
    )


def compute(
    name: str,
    strategies: DocumentStore,
    leaderboard: DocumentStore,
    service: BarService,
    profiles: SpreadProfiles,
) -> ModelRecord:
    """``name``'s record (module docstring)."""
    return record_of(walk_model(name, strategies, leaderboard, service, profiles))


class Background:
    """Each saved model's document, computed once in a background thread (``thread``: else at
    once, the tests'), stored for good; a failure is tried again ``RETRY_S`` later."""

    thread_name = "model-records"

    def __init__(
        self,
        store: DocumentStore,
        strategies: DocumentStore,
        leaderboard: DocumentStore,
        service: BarService,
        profiles: SpreadProfiles,
        *,
        thread: bool = True,
    ) -> None:
        self._store, self._strategies, self._leaderboard = store, strategies, leaderboard
        self._service, self._profiles = service, profiles
        self._lock = threading.Lock()
        self._failed: dict[str, tuple[str, float]] = {}  # why, when
        self._waiting: set[str] = set()
        self._queue: queue.Queue[str | None] | None = None
        self._thread: threading.Thread | None = None
        if thread:
            self._queue = queue.Queue()
            self._thread = threading.Thread(target=self._loop, name=self.thread_name, daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the thread (a walk under way past ``timeout`` is a daemon) and close the store."""
        if self._queue is not None and self._thread is not None:
            self._queue.put(None)
            self._thread.join(timeout)
        self._store.close()

    def stamp(self, name: str) -> str | None:
        """The saved model's fingerprint: a name deleted and saved again is another model, and a
        robustness check of it (BT3) is not."""
        found = self._strategies.get(name)
        if found is None:
            return None
        model = cast("Document", found[1].get("model") or {})
        cast("Document", model.get("evidence") or {}).pop("passport", None)
        return hashlib.sha1(json.dumps(found[1], sort_keys=True).encode()).hexdigest()  # noqa: S324 - a name

    def key(self, name: str) -> str:
        """Where ``name``'s document is stored."""
        return name

    def key_of(self, name: str, document: Document) -> str:
        """Where a computed ``document`` is stored: ``key`` unless it says otherwise."""
        del document
        return self.key(name)

    def stored(self, name: str) -> Document | None:
        """``name``'s document, unless it was made for another model of that name (one stored
        before the fingerprint, AG5's, is kept as it is)."""
        found = self._store.get(self.key(name))
        if found is None or found[1].get("model", self.stamp(name)) != self.stamp(name):
            return None
        return found[1]

    def state(
        self, name: str
    ) -> tuple[Literal["ready", "computing", "failed"], Document | None, str | None]:
        """``name``'s (status, document, why it failed), its computing started."""
        document = self.stored(name)
        if document is not None:
            return "ready", document, None
        with self._lock:
            failed = self._failed.get(name)
            if failed is not None and time.monotonic() - failed[1] < RETRY_S:
                return "failed", None, failed[0]
            self._failed.pop(name, None)
            if name in self._waiting:
                return "computing", None, None
            self._waiting.add(name)
        if self._queue is None:
            self._make(name)
            return self.state(name)
        self._queue.put(name)
        return "computing", None, None

    def peek(self, name: str) -> tuple[Literal["ready", "computing", "failed"], str | None]:
        """``name``'s status without starting it (not asked yet: computing)."""
        if self.stored(name) is not None:
            return "ready", None
        with self._lock:
            failed = self._failed.get(name)
        return ("failed", failed[0]) if failed is not None else ("computing", None)

    def compute(self, name: str) -> Document:
        raise NotImplementedError

    def _loop(self) -> None:
        assert self._queue is not None  # noqa: S101 - the thread's
        while (name := self._queue.get()) is not None:
            self._make(name)

    def _make(self, name: str) -> None:
        try:
            stamp = self.stamp(name)
            document = {**self.compute(name), "model": stamp}
            key = self.key_of(name, document)
            held = self._store.get(key)
            self._store.put(key, 0 if held is None else held[0], document)
        except (ChartLabError, ValueError) as e:
            with self._lock:
                self._failed[name] = (str(e), time.monotonic())
        except Exception as e:
            logger.exception("The %s of %s failed", self.thread_name, name)
            with self._lock:
                self._failed[name] = (f"It could not be computed: {e}", time.monotonic())
        finally:
            with self._lock:
                self._waiting.discard(name)


class Records(Background):
    """Each saved model's record (module docstring)."""

    def get(self, name: str) -> RecordState:
        """``name``'s record, or its computing started."""
        status, document, note = self.state(name)
        record = None if document is None else ModelRecord.model_validate(document["record"])
        return RecordState(status=status, record=record, note=note)

    def keep(self, name: str, record: ModelRecord) -> None:
        """A record made elsewhere (a trend portfolio's row, BT4), by a name no model is saved
        under."""
        held = self._store.get(name)
        document: Document = {
            "schema_version": SCHEMA_VERSION,
            "record": record.model_dump(mode="json"),
        }
        self._store.put(name, 0 if held is None else held[0], document)

    def compute(self, name: str) -> Document:
        record = compute(name, self._strategies, self._leaderboard, self._service, self._profiles)
        return {"schema_version": SCHEMA_VERSION, "record": record.model_dump(mode="json")}
