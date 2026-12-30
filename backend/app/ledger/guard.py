r"""The portfolio's guard (RM4, ADR 0228): rules that speak once, US assets, the ledger's health.

**A rule speaks once.** With :math:`x_i` a rule's number for item :math:`i` (a holding's weight,
say), :math:`L` its limit and :math:`b` its band, the items told of after a check are

.. math::

    T_t = \{i \in T_{t-1} : x_i \ge L - b\} \cup \{i : x_i > L\}

and the check speaks of :math:`\{i : x_i > L,\ i \notin T_{t-1}\ \text{or}\ x_i < L - b\}`, the
new ones of :math:`T_t`: one message on the crossing (the Risk tab's own strict ``>``), none until
the number was below :math:`L - b` at a check. An item that is gone (sold) has no number and is
armed again. A rule whose numbers cannot be computed (no VaR, no dollar rate) keeps :math:`T`.
A rule switched off forgets its :math:`T`, so switched on again it speaks of what is above then.

**US assets** (the user's answers 5 and 6): the securities held in the accounts of securities
whose issuer is American, shares and funds, in dollars, against $60,000: what a person who is not
a US citizen or resident may leave in US assets before their estate files a US return (the
Internal Revenue Code, sections 2102(b)(1) and 6018(a)(2); a statutory number, not indexed). A
fund's own holdings are the fund's, so an account valued by its balances is out. The dollar cash
of the accounts marked as a US broker's is a line of its own, not in the sum: the sources disagree.

**The ledger's health**: what makes every other number wrong. A holding with no price, bars whose
last close is older than ``performance.STALE_DAYS``, a price or a balance the user typed longer
ago than Settings > Portfolio's days, a split Yahoo has and the ledger does not, and cash more
than :data:`CASH_SLACK` below 0 (a deposit, or a conversion, not typed). An issue is there or not:
its number is 1, its limit and band 0.
"""

from __future__ import annotations

import hashlib
import logging
import math
import threading
import time
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.data.trading_calendar import nyse_last_close
from app.display import fmt
from app.ledger.allocation import Position
from app.ledger.book import TRADES, Book, Currency, Txn, ordered
from app.ledger.employer import Award, splits_since
from app.ledger.performance import SPLIT_DAYS, STALE_DAYS, Account, PriceOf, by_balances
from app.ledger.securities import Security
from app.models.settings import GuardRule
from app.pulse import Pulse

logger = logging.getLogger(__name__)

US_LIMIT = 60_000.0
#: A crossing of the US assets is told again only after they were below 95% of the limit: the
#: band of the other rules is in points of a weight, and a day's move of the market is more.
US_BAND = 0.05 * US_LIMIT
#: Cash this far below 0 (in its currency) is a missing row, not rounding.
CASH_SLACK = 1.0
#: The daily check: this long after the close (the day's bars are out), asked every quarter of an
#: hour, and with what there is once a bar is missing this long (a halted symbol, no network).
GRACE_S = 1800.0
POLL_S = 900.0
GIVE_UP_S = 3 * 3600.0
FIRST_S = 60.0  # after the start, when a missed session is checked

Readings = Mapping[str, float]
IssueKind = Literal[
    "no_price", "stale_price", "typed_price", "split", "award_split", "cash", "balance"
]


def step(
    told: Mapping[str, date], values: Readings, limit: float, band: float, day: date
) -> tuple[dict[str, date], list[str]]:
    """The items told of after the check of ``day`` (each with the day it was told) and the ones
    it speaks of, largest first (module docstring)."""
    kept = {i: d for i, d in told.items() if i in values and values[i] >= limit - band}
    new = sorted(
        (i for i, v in values.items() if v > limit and i not in kept), key=lambda i: (-values[i], i)
    )
    return kept | dict.fromkeys(new, day), new


# US assets


@dataclass(frozen=True, slots=True)
class UsAsset:
    symbol: str
    name: str | None
    value: float
    #: The user confirmed the issuer's country; else it is the app's suggestion.
    checked: bool


@dataclass(frozen=True, slots=True)
class UsAssets:
    """In dollars: each security, largest first, their sum, and the US brokers' dollar cash."""

    lines: list[UsAsset]
    total: float
    cash: float


def us_assets(
    lines: Sequence[Position],
    known: Mapping[str, Security],
    us_brokers: Collection[int],
    rate: float,
) -> UsAssets:
    values: dict[str, float] = {}
    for p in lines:
        if p.symbol is not None and p.units > 0 and known[p.symbol].issuer.country == "US":
            values[p.symbol] = values.get(p.symbol, 0.0) + p.value / rate
    held = [UsAsset(s, known[s].name, v, known[s].checked) for s, v in values.items()]
    cash = sum(
        p.value for p in lines if p.cash and p.currency == "USD" and p.account_id in us_brokers
    )
    return UsAssets(
        sorted(held, key=lambda a: (-a.value, a.symbol)), sum(values.values()), cash / rate
    )


# The ledger's health


@dataclass(frozen=True, slots=True)
class Issue:
    """One thing to fix: a price's is the symbol's in every account; ``day`` is the last price's
    or balance's, or the split's."""

    kind: IssueKind
    account_id: int | None = None
    symbol: str | None = None
    currency: Currency | None = None
    day: date | None = None
    ratio: float | None = None

    @property
    def key(self) -> str:
        """The same issue as its price or balance grows older; each split is one."""
        what = [self.kind, self.account_id, self.symbol or self.currency]
        return "|".join(
            map(str, [*what, self.day] if self.kind in ("split", "award_split") else what)
        )


#: A symbol's splits: (the day, the ratio).
Splits = Mapping[str, Sequence[tuple[date, float]]]


def _booked(t: Txn, day: date, ratio: float, mine: Sequence[Txn]) -> bool:
    """Whether the split ``t`` of a holding is Yahoo's of ``day``: a broker may book it some days
    later, which changes nothing unless a trade of ``mine`` between the two was in other units."""
    if t.day == day:
        return True
    first, last = sorted((t.day, day))
    return (
        (last - first).days <= SPLIT_DAYS
        and math.isclose(t.ratio or 1.0, ratio, rel_tol=0.01)
        and not any(x.kind in TRADES and first <= x.day < last for x in mine)
    )


def first_trades(txns: Iterable[Txn]) -> dict[tuple[int, str], Txn]:
    """Each account's first trade of each symbol, sold since or not."""
    out: dict[tuple[int, str], Txn] = {}
    for t in ordered(txns):
        if t.kind in TRADES and t.symbol is not None:
            out.setdefault((t.account_id, t.symbol), t)
    return out


def missing_splits(
    txns: Sequence[Txn], splits: Splits, until: date
) -> list[tuple[Txn, date, float]]:
    """``splits`` after an account's first trade of the symbol (given with each) and not in the
    ledger. One after the last unit was sold counts too: the bars are in its terms, so the days it
    was held are worth a fraction of what they were until it is typed."""
    rows = defaultdict[tuple[int, str | None], list[Txn]](list)
    for t in txns:
        rows[t.account_id, t.symbol].append(t)
    return [
        (first, day, ratio)
        for key, first in first_trades(txns).items()
        for day, ratio in splits.get(key[1], ())
        if first.day < day <= until
        and not any(t.kind == "split" and _booked(t, day, ratio, rows[key]) for t in rows[key])
    ]


def health(
    accounts: Sequence[Account],
    txns: Sequence[Txn],
    book: Book,
    price_of: PriceOf,
    splits: Splits,
    typed_days: int,
    day: date,
) -> list[Issue]:
    """Every issue of ``accounts`` on ``day`` (module docstring); ``book`` is their ``txns``'."""
    out: list[Issue] = []
    held: dict[str, Currency] = {h.symbol: h.currency for h in book.holdings.values()}
    for symbol, currency in held.items():
        prices = price_of(symbol)
        at = -1 if prices is None else prices.at(day.toordinal())
        if prices is None or at < 0:
            out.append(Issue("no_price", symbol=symbol, currency=currency))
            continue
        last = date.fromordinal(int(prices.days[at]))
        if (day - last).days > (typed_days if prices.typed else STALE_DAYS):
            kind: IssueKind = "typed_price" if prices.typed else "stale_price"
            out.append(Issue(kind, symbol=symbol, currency=currency, day=last))
    for first, split, ratio in missing_splits(txns, splits, day):
        out.append(Issue("split", first.account_id, first.symbol, first.currency, split, ratio))
    rows = {a.id: [t for t in txns if t.account_id == a.id] for a in accounts}
    funds = {a.id for a in accounts if by_balances(a, rows[a.id])}
    for (account, currency), amount in book.cash.items():
        # A fund's value is its balance: what a withdrawal takes from it is no cash account's.
        by_balance = account in funds and account in book.balances
        if amount < -CASH_SLACK and not by_balance:
            out.append(Issue("cash", account, currency=currency))
    for a in accounts:
        mine = rows[a.id]
        if not mine or a.id not in funds:
            continue
        balance = book.balances.get(a.id)
        if balance is not None and balance.amount == 0:  # emptied: nothing to update
            continue
        last = min(t.day for t in mine) if balance is None else balance.day
        if (day - last).days > typed_days:
            out.append(Issue("balance", a.id, currency=a.currency, day=last))
    return out


def award_splits(awards: Sequence[Award], splits: Splits, today: date) -> list[Issue]:
    """The splits the employer's shares do not count yet (RM10), one a symbol and a day."""
    found = {(a.symbol, *s) for a in awards for s in splits_since(a, splits, today)}
    return [
        Issue("award_split", symbol=symbol, day=day, ratio=ratio)
        for symbol, day, ratio in sorted(found)
    ]


def issue_text(i: Issue, names: Mapping[int, str]) -> str:
    """An issue in a few words, for the message; the page has its days and its fix."""
    account = "" if i.account_id is None else names[i.account_id]
    return {
        "no_price": f"{i.symbol} has no price",
        "stale_price": f"{i.symbol}'s last close is old",
        "typed_price": f"the price you typed for {i.symbol} is old",
        "split": f"a split of {i.symbol} is not in the ledger",
        "award_split": f"a split of {i.symbol} is not in your employer's shares",
        "cash": f"{account}'s {i.currency} cash is below 0",
        "balance": f"{account}'s balance is old",
    }[i.kind]


# The daily check


@dataclass(frozen=True, slots=True)
class Reading:
    """The rules' numbers on a day: each rule's items (None: not computable), its limit and band,
    the ones that speak, the issues' words by key, and Yahoo's splits as read."""

    values: Mapping[GuardRule, Readings | None]
    limits: Mapping[GuardRule, tuple[float, float]]
    speaks: Collection[GuardRule]
    issues: Mapping[str, str]
    splits: Splits


class State(BaseModel):
    """What the guard remembers: the last session checked with its closes, each rule's items told
    of with the day they were, and Yahoo's splits of the held symbols."""

    checked: date | None = None
    told: dict[str, dict[str, date]] = Field(default_factory=dict[str, dict[str, date]])
    splits: dict[str, list[tuple[date, float]]] = Field(
        default_factory=dict[str, list[tuple[date, float]]]
    )


@dataclass(frozen=True, slots=True)
class Said:
    """A rule's message. ``key``: the same session, rule and items are written once."""

    rule: GuardRule
    title: str
    body: str
    key: str


_TITLES: dict[GuardRule, str] = {
    "holding": "One holding above {}",
    "currency": "One currency above {}",
    "sector": "One sector above {}",
    "var_share": "One holding above {} of the VaR",
    "top5": "The five largest holdings above {} together",
    "drift": "A group more than {} from its target",
    "us_assets": "US assets above $60,000",
    "health": "The ledger needs a look",
}
_NAMED = 5  # the items a message names; the rest counted


def said(rule: GuardRule, items: Sequence[str], reading: Reading, session: date) -> Said:
    """The notification centre's message: names and percents, no amount."""
    values, limit = reading.values[rule] or {}, reading.limits[rule][0]
    words = [
        reading.issues[i] if rule == "health" else f"{i} {fmt(values[i], 'fraction')}".strip()
        for i in items[:_NAMED]
    ]
    if len(items) > _NAMED:
        words.append(f"and {fmt(len(items) - _NAMED, 'count')} more")
    body = (
        "What the ledger holds in US securities is above what an estate of a person who is not a "
        "US resident may hold with no US estate tax return. An estimate, not tax advice."
        if rule == "us_assets"
        else ", ".join(words)
    )
    digest = hashlib.sha256("\n".join([rule, *sorted(items)]).encode()).hexdigest()[:16]
    title = f"Portfolio: {_TITLES[rule].format(fmt(limit, 'fraction'))}"
    return Said(rule, title, body, f"guard:{session}:{digest}")


def telegram_text(count: int) -> str:
    """The Telegram message: it is given how many rules were crossed and nothing else."""
    rules = "a portfolio rule was" if count == 1 else f"{fmt(count, 'count')} portfolio rules were"
    return f"ChartLab: {rules} crossed. Open ChartLab to see."


class GuardService:
    """The check once a New York session, after its close, by the closes (the user's answer 3);
    a session missed (the computer was off) is checked at the next start, the last one only.

    ``refresh`` brings the held symbols' bars up to a session, those fetched before a moment again
    (whether they are all there), and ``read`` gives the numbers (None: the ledger is empty).
    ``say`` writes the messages before the state is saved: a crash between the two writes the same
    keys again, once."""

    def __init__(
        self,
        load: Callable[[], str | None],
        save: Callable[[str], None],
        refresh: Callable[[date, float], bool],
        read: Callable[[date, Splits], Reading | None],
        say: Callable[[Sequence[Said]], None],
        *,
        clock: Callable[[], float] = time.time,
        thread: bool = True,
    ) -> None:
        self._load, self._save, self._clock = load, save, clock
        self._refresh, self._read, self._say = refresh, read, say
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.pulse = Pulse(clock)
        if thread:
            self._thread = threading.Thread(target=self._loop, name="guard", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def state(self) -> State:
        text = self._load()
        return State() if text is None else State.model_validate_json(text)

    def step(self, now: bool = False) -> int:
        """Check the last closed session if it was not; ``now``: check it again (the page's Check
        now). How many messages it wrote."""
        with self._lock:
            at = self._clock()
            close = nyse_last_close(at if now else at - GRACE_S)
            session = datetime.fromtimestamp(close, UTC).date()
            state = self.state()
            if not now and state.checked is not None and state.checked >= session:
                return 0
            ready = self._refresh(session, min(close + GRACE_S, at))
            final = at >= close + (GRACE_S if ready else GIVE_UP_S)
            if not final and not now:
                return 0  # a session's bar is not here yet: the next step asks again
            # By hand before the closes are all here: the daily check still reads the session.
            checked = session if final else state.checked
            reading = self._read(session, state.splits)
            if reading is None:
                self._save(State(checked=checked).model_dump_json())
                return 0
            told: dict[str, dict[str, date]] = {}
            out: list[Said] = []
            for rule in reading.speaks:
                before, values = state.told.get(rule, {}), reading.values[rule]
                if values is None:
                    told[rule] = before
                    continue
                told[rule], new = step(before, values, *reading.limits[rule], session)
                if new:
                    out.append(said(rule, new, reading, session))
            if out:
                self._say(out)
            splits = {s: list(v) for s, v in reading.splits.items()}
            self._save(State(checked=checked, told=told, splits=splits).model_dump_json())
            return len(out)

    def _loop(self) -> None:
        wait = FIRST_S
        self.pulse.begin()
        while not self._stop.wait(wait):
            wait = POLL_S
            try:
                self.step()
            except Exception as exc:
                logger.exception("The portfolio's daily check failed")
                self.pulse.end(exc)
            else:
                self.pulse.end()
