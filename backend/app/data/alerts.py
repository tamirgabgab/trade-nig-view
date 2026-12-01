"""Alerts (G8, ADR 0082): a price crossing a level, or one rule condition on a chart's indicators at
a bar's close, checked by one background thread while the app runs.

* **Price**: the symbol's latest price: for a US stock or ETF the live feed streams (A3), its last
  regular-session trade only (none yet, or out of hours: the alert waits; a delayed 1m close
  against live trades would cross for nothing); else the close of its newest 1m bar, read every
  ``POLL_S`` (the provider refreshes it at most once a minute). The alert keeps the side of the
  level its last price was on (``above``: at or over it); a price on the other side is a crossing.
  Live prices are sampled once a second at most (every ``POLL_S`` without new trades). Shortcut: a
  move across the level and back between two samples is missed, as is one while the app is closed
  (a price on the other side at the start fires once); upgrade to the minute bars' highs and lows
  if that matters.
* **Indicator**: one condition of the rule editor (``app.analysis.conditions``) on the alert's
  interval and the chart's series (adjusted, transform, extended hours), on closed bars only
  (``last_closed``): the alert keeps the time of the last closed bar it checked, so each bar is
  checked once, and the bars that closed while the app was closed are checked at the start (they
  fire once, with their count).
* A new or resumed alert first takes its state (the side, the last bar) without firing: history
  never fires.
* ``once``: the alert pauses after it fires. ``every``: a price alert fires on each crossing (at
  most one a minute), an indicator alert on each closed bar the condition holds on.

The alerts, their state and the last ``LOG_SIZE`` firings are one document in ``app.db``.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import ExitStack
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Literal, Self

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.analysis.conditions import Condition, evaluate
from app.analysis.transforms import Transform
from app.backtest.market import last_closed
from app.backtest.signals import IndicatorSource, rule_outputs
from app.backtest.strategy import StrategyIndicator, check_operand
from app.data.bar_service import BarService, BarsResult
from app.data.live import LiveFeed
from app.data.providers.alpaca import serves
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import resolve_params
from app.models.bars import Interval, ts_to_iso_dates
from app.storage.documents import DocumentStore

logger = logging.getLogger(__name__)

POLL_S = 15.0  # a check at least this often
GAP_S = 1.0  # and at most once a second, however fast trades come
INDICATOR_S = 60.0  # indicator alerts: checked once a minute (a bar's close, a minute late at most)
COOLDOWN_S = 60.0  # an `every` price alert fires at most once a minute
MAX_ALERTS = 100
LOG_SIZE = 200
DOCUMENT = "state"
OPS = ("crosses_above", "crosses_below", "gt", "lt")

Side = Literal["above", "below"]
Direction = Literal["crossing", "crossing_up", "crossing_down"]
Trigger = Literal["once", "every"]


class AlertNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "alert_not_found"


class TooManyAlertsError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "too_many_alerts"


class PriceRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["price"]
    direction: Direction = "crossing"
    level: float = Field(gt=0, allow_inf_nan=False)


class IndicatorRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["indicator"]
    interval: Interval
    adjusted: bool = True
    transform: Transform = Transform.NONE
    extended: bool = False
    indicators: list[StrategyIndicator] = Field(
        default_factory=list[StrategyIndicator], max_length=2
    )
    condition: Condition

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.interval.is_seconds:
            raise ValueError(
                f"interval: {self.interval} bars are the chart's only; pick 1m or longer"
            )
        if self.condition.op not in OPS:
            raise ValueError(f"condition: {self.condition.op} is not one of {', '.join(OPS)}")
        outputs: list[list[str]] = []
        for i, ind in enumerate(self.indicators):
            if ind.interval is not None:
                raise ValueError(f"indicators[{i}]: an alert's indicators run on its interval")
            try:
                spec = get_spec(ind.id)
                resolve_params(spec, ind.params)
            except ChartLabError as e:
                raise ValueError(f"indicators[{i}]: {e.detail}") from None
            outputs.append([o.name for o in spec.outputs])
        check_operand(self.condition.left, outputs, "condition.left")
        check_operand(self.condition.right, outputs, "condition.right")
        return self


class AlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=1, max_length=160, description="The alert in words")
    trigger: Trigger = "once"
    active: bool = True
    rule: PriceRule | IndicatorRule = Field(discriminator="kind")


class Alert(AlertIn):
    id: str
    created_at: float
    fired: int = Field(default=0, description="Times it fired")
    fired_at: float | None = None
    side: Side | None = Field(
        default=None, description="Price: the level's side of the last price (null: none yet)"
    )
    checked: int | None = Field(
        default=None, description="Indicator: the last closed bar checked (UTC epoch seconds)"
    )


class Fired(BaseModel):
    seq: int
    alert_id: str
    symbol: str
    title: str
    time: float = Field(description="When it fired (UTC epoch seconds)")
    price: float = Field(description="The price that crossed, or the bar's close")
    bar: str | int | None = Field(
        default=None, description="Indicator: the bar, as /api/bars gives times"
    )
    earlier: int = Field(
        default=0, description="Indicator: bars before it that met the condition while unchecked"
    )


class Alerts(BaseModel):
    alerts: list[Alert] = Field(default_factory=list[Alert], description="Newest first")
    log: list[Fired] = Field(default_factory=list[Fired], description="Newest first")
    seq: int = Field(default=0, description="The newest firing's seq (0: none yet)")


def side_of(price: float, level: float) -> Side:
    return "above" if price >= level else "below"


def crossed(direction: Direction, before: Side | None, after: Side) -> bool:
    """Whether a price moving from ``before`` the level to ``after`` it is the crossing asked."""
    if before is None or before == after:
        return False
    return direction == "crossing" or (direction == "crossing_up") == (after == "above")


class AlertService:
    """The alerts and their checking thread (module docstring); thread-safe."""

    def __init__(
        self,
        store: DocumentStore,
        bars: BarService,
        live: LiveFeed | None,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._store, self._bars, self._live, self._clock = store, bars, live, clock
        self._lock = threading.Lock()
        held = store.get(DOCUMENT)
        self._revision, stored = (0, {}) if held is None else held[:2]
        items = stored.get("alerts")
        state = Alerts.model_validate({**stored, "alerts": []})
        self._log, self._seq = state.log, state.seq
        self._alerts: dict[str, Alert] = {}
        for item in items if isinstance(items, list) else []:  # pyright: ignore[reportUnknownVariableType]
            try:
                alert = Alert.model_validate(item)
            except ValidationError as e:  # an indicator or a limit a later version dropped
                logger.warning("Dropped a stored alert that is no longer valid: %s", e)
                continue
            self._alerts[alert.id] = alert
        self._wake, self._stop = threading.Event(), threading.Event()
        self._thread: threading.Thread | None = None
        self._subscription = ExitStack()
        self._watched: tuple[str, ...] = ()
        self._indicators_at = self._polled_at = 0.0
        if any(a.active for a in self._alerts.values()):
            self._start()

    # ------------------------------------------------------------------ the API's side

    def snapshot(self) -> Alerts:
        with self._lock:
            alerts = sorted(self._alerts.values(), key=lambda a: -a.created_at)
            return Alerts(alerts=alerts, log=list(self._log), seq=self._seq)

    def create(self, body: AlertIn) -> Alert:
        info = self._bars.resolve(body.symbol)
        if isinstance(
            body.rule, IndicatorRule
        ):  # bars it never has: refused now, not ignored later
            self._rule_bars(info.symbol, body.rule, limit=1)
        alert = Alert.model_validate(
            {
                **body.model_dump(),
                "symbol": info.symbol,
                "id": uuid.uuid4().hex,
                "created_at": self._clock(),
            }
        )
        with self._lock:
            if len(self._alerts) >= MAX_ALERTS:
                raise TooManyAlertsError(f"At most {MAX_ALERTS} alerts: delete one first")
            self._alerts[alert.id] = alert
            self._save()
            if not alert.active:  # an undone delete of a paused alert
                return alert
            self._start()
        return self._arm(alert)

    def set_active(self, alert_id: str, active: bool) -> Alert:
        """Pause or resume an alert; resumed, it takes its state afresh (nothing from the pause
        fires)."""
        with self._lock:
            alert = self._get(alert_id)
            if alert.active == active:
                return alert
            alert = alert.model_copy(update={"active": active, "side": None, "checked": None})
            self._alerts[alert_id] = alert
            self._save()
            if not active:
                return alert
            self._start()
        return self._arm(alert)

    def delete(self, alert_id: str) -> None:
        with self._lock:
            self._get(alert_id)
            del self._alerts[alert_id]
            self._save()

    def clear_log(self) -> None:
        with self._lock:
            self._log.clear()
            self._save()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the thread, then close the store."""
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)
        self._subscription.close()
        self._store.close()

    # ------------------------------------------------------------------ checking

    def _arm(self, alert: Alert) -> Alert:
        """Take a new or resumed alert's state now (a crossing from here on fires)."""
        self._apply(alert, self._clock())
        with self._lock:
            return self._alerts.get(alert.id, alert)

    def _start(self) -> None:
        """The checking thread, from the first active alert on (call with the lock held)."""
        if self._thread is None and not self._stop.is_set():
            self._thread = threading.Thread(target=self._run, daemon=True, name="alerts")
            self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._check()
            except Exception:  # the thread outlives anything (a bug, a locked app.db)
                logger.exception("Checking the alerts failed")
            self._wake.wait(POLL_S)
            self._wake.clear()
            self._stop.wait(GAP_S)

    def _check(self) -> None:
        now = self._clock()
        with self._lock:
            alerts = [a for a in self._alerts.values() if a.active]
        self._watch(sorted({a.symbol for a in alerts if isinstance(a.rule, PriceRule)}))
        indicators = now - self._indicators_at >= INDICATOR_S
        if indicators:
            self._indicators_at = now
        polled = now - self._polled_at >= POLL_S
        if polled:
            self._polled_at = now
        for alert in alerts:
            if isinstance(alert.rule, IndicatorRule):
                due = indicators
            else:  # live trades on each wake; a 1m close (a read of its whole cache) every POLL_S
                due = polled or alert.symbol in self._watched
            if due:
                self._apply(alert, now)

    def _watch(self, symbols: list[str]) -> None:
        """Keep the live feed streaming the US price alerts' symbols, each trade waking the
        thread; behind every page's symbols under the stream's cap."""
        if self._live is None:
            return
        streamed = tuple(s for s in symbols if self._streamed(s))
        if streamed == self._watched:
            return
        self._subscription.close()
        self._subscription = ExitStack()
        if streamed:
            self._subscription.enter_context(
                self._live.subscribe(streamed, self._wake.set, background=True)
            )
        self._watched = streamed

    def _streamed(self, symbol: str) -> bool:
        try:
            return serves(self._bars.resolve(symbol))
        except ChartLabError:  # gone from the universe (a deleted synthetic symbol)
            return False

    def _apply(self, alert: Alert, now: float) -> None:
        """Check ``alert`` and store what changed, unless it changed meanwhile (paused, resumed,
        deleted)."""
        try:
            if isinstance(alert.rule, PriceRule):
                new, fired = self._price_step(alert, alert.rule, now)
            else:
                new, fired = self._indicator_step(alert, alert.rule, now)
        except (ChartLabError, ValueError) as e:  # no bars for now: the next check tries again
            logger.debug("Alert %s not checked: %s", alert.id, e)
            return
        except Exception:  # a bug in one alert's check never stops the others
            logger.exception("Checking alert %s failed", alert.id)
            return
        if new is alert:
            return
        with self._lock:
            if self._alerts.get(alert.id) is not alert:
                return
            self._alerts[alert.id] = new
            if fired is not None:
                self._seq += 1
                self._log.insert(0, fired.model_copy(update={"seq": self._seq}))
                del self._log[LOG_SIZE:]
            self._save()

    def _price_step(self, alert: Alert, rule: PriceRule, now: float) -> tuple[Alert, Fired | None]:
        price = self._price(alert.symbol)
        if price is None:
            return alert, None
        side = side_of(price, rule.level)
        if side == alert.side:
            return alert, None
        new = alert.model_copy(update={"side": side})
        cooling = alert.fired_at is not None and now - alert.fired_at < COOLDOWN_S
        if not crossed(rule.direction, alert.side, side) or cooling:
            return new, None
        return self._fired(new, now), self._firing(alert, now, price)

    def _indicator_step(
        self, alert: Alert, rule: IndicatorRule, now: float
    ) -> tuple[Alert, Fired | None]:
        result = self._rule_bars(alert.symbol, rule)
        frame = result.frame
        at = last_closed(frame.time, rule.interval, result.symbol, datetime.fromtimestamp(now, UTC))
        if at < 0 or (alert.checked is not None and int(frame.time[at]) <= alert.checked):
            return alert, None
        closed = frame.take(slice(0, at + 1))
        new = alert.model_copy(update={"checked": int(closed.time[-1])})
        if alert.checked is None:
            return new, None
        source = IndicatorSource(closed, rule.interval, lambda _: closed, (), result.symbol)
        signal = evaluate([rule.condition], closed, rule_outputs(rule.indicators, source))
        hits = np.flatnonzero(signal & (closed.time > alert.checked))
        if not len(hits):
            return new, None
        k = int(hits[-1])
        times = closed.time[k : k + 1]
        bar = int(times[0]) if rule.interval.is_intraday else ts_to_iso_dates(times)[0]
        fired = self._firing(alert, now, float(closed.close[k]))
        return self._fired(new, now), fired.model_copy(
            update={"bar": bar, "earlier": len(hits) - 1}
        )

    def _price(self, symbol: str) -> float | None:
        """The latest price (module docstring); None when there is none (extended hours)."""
        info = self._bars.resolve(symbol)
        if self._live is not None and serves(info):  # its live trades only (module docstring)
            ticks = self._live.since(0, [info.symbol])[1]
            return ticks[0].price if ticks and ticks[0].regular else None
        try:
            frame = self._bars.get_bars(info.symbol, Interval.MIN1, adjusted=False, limit=1).frame
        except ChartLabError:  # no minute bars (a synthetic symbol): the last daily close
            return self._bars.quote(info.symbol).last
        return float(frame.close[-1]) if len(frame) else None

    def _rule_bars(self, symbol: str, rule: IndicatorRule, limit: int = 5000) -> BarsResult:
        return self._bars.get_bars(
            symbol,
            rule.interval,
            adjusted=rule.adjusted,
            transform=rule.transform,
            extended=rule.extended,
            limit=limit,
        )

    @staticmethod
    def _fired(alert: Alert, now: float) -> Alert:
        return alert.model_copy(
            update={
                "fired": alert.fired + 1,
                "fired_at": now,
                "active": alert.trigger == "every",
            }
        )

    @staticmethod
    def _firing(alert: Alert, now: float, price: float) -> Fired:
        return Fired(
            seq=0, alert_id=alert.id, symbol=alert.symbol, title=alert.title, time=now, price=price
        )

    def _get(self, alert_id: str) -> Alert:
        """The alert (call with the lock held)."""
        alert = self._alerts.get(alert_id)
        if alert is None:
            raise AlertNotFoundError(f"No alert {alert_id!r}: deleted meanwhile?")
        return alert

    def _save(self) -> None:
        """Store every alert and the log (call with the lock held)."""
        state = Alerts(alerts=list(self._alerts.values()), log=self._log, seq=self._seq)
        self._revision = self._store.put(DOCUMENT, self._revision, state.model_dump(mode="json"))[0]
