"""The real portfolio's ledger in ``app.db`` (XY12, ADR 0190): accounts, transactions, the CSV
imports that wrote them and the column mappings the user saved.

A change is checked before it is written: ``add`` and the deletes take a ``check`` that sees every
transaction as the change would leave them (``app.ledger.book.run``) and raises to refuse it, all
under the store's lock, so two requests never both pass on the same state. An import's rows carry
its id, and undoing it deletes them and its row in one transaction: the tables are then exactly as
before it. The tables are created by ``app.storage.schema``'s migration to version 6 and, for a new
file, here: both run :data:`SCHEMA`; version 7 adds :data:`SCHEMA_V7` (XY13's baskets and prices),
version 8 :data:`SCHEMA_V8` (XY14's and XY15's account terms, targets and carried loss),
version 10 :data:`SCHEMA_V10` (RM0's securities), version 12 :data:`SCHEMA_V12` (RM3's
withholding and reported half-years), version 13 :data:`SCHEMA_V13` (RM4's US brokers and guard),
version 14 :data:`SCHEMA_V14` (RM5's stand-ins), version 15 :data:`SCHEMA_V15` (RM8's fees of
the funds), version 17 :data:`SCHEMA_V17` (RM9's theses, rules and answers), version 18
:data:`SCHEMA_V18` (RM10's awards and goals), version 19 :data:`SCHEMA_V19` (UI2's rows of an
import as their file gave them, once edited) and version 21 :data:`SCHEMA_V21` (DH4's assets, loans
and mortgage balances).
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Literal, cast

from app.data.issuers import Country, Issuer, IssuerKind
from app.ledger.book import Currency, Kind, Txn, same
from app.ledger.employer import Award
from app.ledger.goals import Goal
from app.ledger.worth import Asset, Loan, Step
from app.planner.mortgage import RateKind, Repayment, Track
from app.storage.documents import connect

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS ledger_accounts (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL UNIQUE,
    currency TEXT NOT NULL,
    kind     TEXT NOT NULL,
    created  REAL NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_imports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    created    REAL NOT NULL,
    file_name  TEXT NOT NULL,
    mapping    TEXT NOT NULL,
    rows       INTEGER NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id  INTEGER NOT NULL,
    day         TEXT NOT NULL,
    kind        TEXT NOT NULL,
    currency    TEXT NOT NULL,
    symbol      TEXT,
    units       REAL,
    amount      REAL,
    fee         REAL NOT NULL DEFAULT 0,
    tax         REAL NOT NULL DEFAULT 0,
    ratio       REAL,
    to_currency TEXT,
    to_amount   REAL,
    value_date  TEXT,
    note        TEXT NOT NULL DEFAULT '',
    import_id   INTEGER,
    created     REAL NOT NULL
)""",
    "CREATE INDEX IF NOT EXISTS ledger_transactions_account "
    "ON ledger_transactions (account_id, day)",
    """CREATE TABLE IF NOT EXISTS ledger_mappings (
    name    TEXT PRIMARY KEY,
    mapping TEXT NOT NULL,
    updated REAL NOT NULL
)""",
)
#: XY13 (ADR 0191), schema version 7: the basket a fund's (or a Model portfolio's) value follows
#: between its balances, in percent, and the prices the user types for a symbol with no bars.
SCHEMA_V7 = (
    """CREATE TABLE IF NOT EXISTS ledger_baskets (
    account_id  INTEGER PRIMARY KEY,
    members     TEXT NOT NULL,
    cash        REAL NOT NULL DEFAULT 0,
    fee_balance REAL NOT NULL DEFAULT 0,
    fee_deposit REAL NOT NULL DEFAULT 0,
    hedged      REAL NOT NULL DEFAULT 0,
    updated     REAL NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_prices (
    symbol TEXT NOT NULL,
    day    TEXT NOT NULL,
    price  REAL NOT NULL,
    PRIMARY KEY (symbol, day)
)""",
)
#: XY14 and XY15 (ADR 0194), schema version 8: each account's trading fee (the minimum in its
#: currency, the percent) and its tax exemption (NULL: by its kind); a set of target weights per
#: dimension (percent, JSON), one active; a loss carried from before the ledger and its year.
SCHEMA_V8 = (
    """CREATE TABLE IF NOT EXISTS ledger_account_terms (
    account_id INTEGER PRIMARY KEY,
    fee_min    REAL NOT NULL DEFAULT 0,
    fee_pct    REAL NOT NULL DEFAULT 0,
    tax_exempt INTEGER
)""",
    """CREATE TABLE IF NOT EXISTS ledger_targets (
    dimension TEXT PRIMARY KEY,
    weights   TEXT NOT NULL,
    active    INTEGER NOT NULL DEFAULT 0,
    updated   REAL NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_carried_loss (
    id     INTEGER PRIMARY KEY CHECK (id = 1),
    amount REAL NOT NULL,
    year   INTEGER NOT NULL
)""",
)
#: RM0 (ADR 0216), schema version 10: the user's own word on what a security is to the tax: a share
#: or a fund, and its issuer's country. A symbol with no row takes the universe's suggestion.
SCHEMA_V10 = (
    """CREATE TABLE IF NOT EXISTS ledger_securities (
    symbol  TEXT PRIMARY KEY,
    kind    TEXT NOT NULL,
    country TEXT NOT NULL,
    updated REAL NOT NULL
)""",
)
#: RM3 (ADR 0225), schema version 12: whether an account's broker withholds Israel's tax at a sale
#: (no row: by the account's currency), and each half-year the user marked as reported to the Tax
#: Authority, with the advance paid if they typed it.
SCHEMA_V12 = (
    """CREATE TABLE IF NOT EXISTS ledger_withholding (
    account_id INTEGER PRIMARY KEY,
    withheld   INTEGER NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_advances (
    year    INTEGER NOT NULL,
    half    INTEGER NOT NULL CHECK (half IN (1, 2)),
    paid    REAL,
    updated REAL NOT NULL,
    PRIMARY KEY (year, half)
)""",
)
#: RM4 (ADR 0228), schema version 13: the accounts a US broker holds (a row: it does), and what the
#: portfolio's guard remembers (``app.ledger.guard.State``).
SCHEMA_V13 = (
    """CREATE TABLE IF NOT EXISTS ledger_us_brokers (
    account_id INTEGER PRIMARY KEY
)""",
    """CREATE TABLE IF NOT EXISTS ledger_guard (
    id    INTEGER PRIMARY KEY CHECK (id = 1),
    state TEXT NOT NULL
)""",
)
#: RM5 (ADR 0232), schema version 14: what the user picked to stand for a holding before it had
#: prices (``app.ledger.stress.StandIn``). A symbol with no row takes the suggestion.
SCHEMA_V14 = (
    """CREATE TABLE IF NOT EXISTS ledger_stand_ins (
    symbol   TEXT PRIMARY KEY,
    stand_in TEXT NOT NULL,
    how      TEXT NOT NULL CHECK (how IN ('asis', 'hedged', 'beta')),
    updated  REAL NOT NULL
)""",
)
#: RM8 (ADR 0238), schema version 15: a fund's yearly fee as the user confirmed or typed it, in
#: percent. A fund with no row takes the suggestion (``app.data.fund_fees``).
SCHEMA_V15 = (
    """CREATE TABLE IF NOT EXISTS ledger_fund_fees (
    symbol  TEXT PRIMARY KEY,
    fee_pct REAL NOT NULL,
    updated REAL NOT NULL
)""",
)
#: RM9 (ADR 0242), schema version 17: a symbol's thesis in versions (the newest counts), a personal
#: rule's in versions (``value`` null: switched off from then) and what the user said of a trade
#: (``app.ledger.rules.Trade``): why it broke a rule, and whether a sale was for the reason written.
#: No Claude tool reads them, so they are beside the transactions, which one does.
SCHEMA_V17 = (
    """CREATE TABLE IF NOT EXISTS ledger_theses (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol    TEXT NOT NULL,
    written   REAL NOT NULL,
    why       TEXT NOT NULL,
    sell_when TEXT NOT NULL,
    review    TEXT NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_rules (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    rule    TEXT NOT NULL,
    value   REAL,
    written REAL NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_answers (
    account_id INTEGER NOT NULL,
    day        TEXT NOT NULL,
    symbol     TEXT NOT NULL,
    side       TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    reason     TEXT NOT NULL DEFAULT '',
    as_written INTEGER,
    PRIMARY KEY (account_id, day, symbol, side)
)""",
)
#: RM10 (ADR 0244), schema version 18: the employer's shares, a row an RSU grant or an ESPP purchase
#: (``app.ledger.employer.Award``), and the goals with the accounts that serve each
#: (``app.ledger.goals.Goal``). No Claude tool reads either.
SCHEMA_V18 = (
    """CREATE TABLE IF NOT EXISTS ledger_awards (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL CHECK (kind IN ('rsu', 'espp')),
    symbol       TEXT NOT NULL,
    day          TEXT NOT NULL,
    units        REAL NOT NULL,
    price        REAL NOT NULL,
    vest_years   INTEGER NOT NULL,
    cliff_months INTEGER NOT NULL,
    vest_every   INTEGER NOT NULL,
    sold         REAL NOT NULL,
    saved        TEXT NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_goals (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    day      TEXT NOT NULL,
    amount   REAL NOT NULL,
    linked   INTEGER NOT NULL,
    deposit  REAL NOT NULL,
    accounts TEXT NOT NULL,
    employer INTEGER NOT NULL
)""",
)
#: UI2 (ADR 0256), schema version 19: a row of an import as its file gave it, kept while the
#: transaction differs from it. The next file that holds the row is then known by it.
SCHEMA_V19 = (
    """CREATE TABLE IF NOT EXISTS ledger_edits (
    txn_id   INTEGER PRIMARY KEY,
    imported TEXT NOT NULL
)""",
)
#: DH4 (ADR 0294), schema version 21: what is owned and owed outside the accounts
#: (``app.ledger.worth``), its typed values and balances as JSON [day, amount] rows; and the bank's
#: balances of the mortgage of an apartment of the Planner, by the choice in Net worth and the
#: mortgage's own day and amount, as another apartment may take the choice. No Claude tool reads
#: them.
SCHEMA_V21 = (
    """CREATE TABLE IF NOT EXISTS ledger_assets (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    kind     TEXT NOT NULL,
    currency TEXT NOT NULL,
    pace     REAL NOT NULL,
    amounts  TEXT NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_loans (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    day          TEXT NOT NULL,
    amount       REAL NOT NULL,
    months       INTEGER NOT NULL,
    rate_kind    TEXT NOT NULL,
    rate         REAL NOT NULL,
    linked       INTEGER NOT NULL,
    reset_months INTEGER NOT NULL,
    repayment    TEXT NOT NULL,
    balances     TEXT NOT NULL
)""",
    """CREATE TABLE IF NOT EXISTS ledger_mortgages (
    apartment TEXT NOT NULL,
    day       TEXT NOT NULL,
    amount    REAL NOT NULL,
    balances  TEXT NOT NULL,
    PRIMARY KEY (apartment, day, amount)
)""",
)
_COLUMNS = (
    "id, account_id, day, kind, currency, symbol, units, amount, fee, tax, ratio, to_currency, "
    "to_amount, value_date, note, import_id, "
    "(SELECT imported FROM ledger_edits WHERE txn_id = ledger_transactions.id)"
)
_GOAL = "name, day, amount, linked, deposit, accounts, employer"
_ASSET = "name, kind, currency, pace, amounts"
_LOAN = "name, day, amount, months, rate_kind, rate, linked, reset_months, repayment, balances"
_AWARD = "kind, symbol, day, units, price, vest_years, cliff_months, vest_every, sold, saved"
#: Sees every transaction as a change would leave them; raises to refuse the change.
Check = Callable[[list[Txn]], None]


@dataclass(frozen=True, slots=True)
class AccountRow:
    id: int
    name: str
    currency: Currency
    kind: str


@dataclass(frozen=True, slots=True)
class BasketRow:
    """A basket in percent: each member's weight, the cash's, the fees a year and of a deposit, and
    the hedged share of a foreign member's currency."""

    account_id: int
    members: list[tuple[str, float]]
    cash: float
    fee_balance: float
    fee_deposit: float
    hedged: float


@dataclass(frozen=True, slots=True)
class TermsRow:
    """An account's fee (the minimum in its currency, the percent), exemption (None: by its kind),
    whether its broker withholds Israel's tax at a sale (None: by its currency) and whether a US
    broker holds it."""

    fee_min: float = 0.0
    fee_pct: float = 0.0
    tax_exempt: bool | None = None
    tax_withheld: bool | None = None
    us_broker: bool = False


@dataclass(frozen=True, slots=True)
class TargetsRow:
    weights: dict[str, float]
    active: bool


@dataclass(frozen=True, slots=True)
class ImportRow:
    id: int
    account_id: int
    created: float
    file_name: str
    rows: int


@dataclass(frozen=True, slots=True)
class ThesisRow:
    #: UTC s, by the server's clock.
    written: float
    why: str
    sell_when: str
    review: date


#: A trade (``app.ledger.rules.Key``): the account, the day, the symbol and its side.
TradeKey = tuple[int, date, str, Literal["buy", "sell"]]
#: The reason, and whether it was the one written in the thesis; ("", None): nothing was said.
Answer = tuple[str, bool | None]


@dataclass(frozen=True, slots=True)
class Words:
    """What the user says of a trade as they save it: a new version of its symbol's thesis (why,
    sell_when, review), if one is written, and what :meth:`LedgerStore.save_answer` takes."""

    trade: TradeKey
    thesis: tuple[str, str, date] | None
    said: Mapping[str, str | bool | None]


class DuplicateNameError(Exception):
    """An account of that name exists."""


def _day(text: str | None) -> date | None:
    return None if text is None else date.fromisoformat(text)


def _txn(row: tuple[Any, ...]) -> Txn:
    return Txn(
        id=row[0],
        account_id=row[1],
        day=date.fromisoformat(row[2]),
        kind=cast("Kind", row[3]),
        currency=cast("Currency", row[4]),
        symbol=row[5],
        units=row[6],
        amount=row[7],
        fee=row[8],
        tax=row[9],
        ratio=row[10],
        to_currency=row[11],
        to_amount=row[12],
        value_date=_day(row[13]),
        note=row[14],
        import_id=row[15],
        as_imported=None if row[16] is None else _txn((*json.loads(row[16]), None)),
    )


def _trade(t: Txn) -> TradeKey | None:
    """The key of what was said of a buy or a sale (``ledger_answers``); None: another kind."""
    if t.kind not in ("buy", "sell") or t.symbol is None:
        return None
    return t.account_id, t.day, t.symbol, t.kind


def _answer_key(trade: TradeKey) -> tuple[int, str, str, str]:
    return trade[0], trade[1].isoformat(), trade[2], trade[3]


def _values(t: Txn) -> tuple[Any, ...]:
    """A transaction as its row, without its id, its import and when it was added."""
    return (
        t.account_id,
        t.day.isoformat(),
        t.kind,
        t.currency,
        t.symbol,
        t.units,
        t.amount,
        t.fee,
        t.tax,
        t.ratio,
        t.to_currency,
        t.to_amount,
        None if t.value_date is None else t.value_date.isoformat(),
        t.note,
    )


def _goal(g: Goal) -> tuple[Any, ...]:
    """A goal as its row, without its id."""
    accounts = json.dumps(list(g.accounts))
    return (g.name, g.day.isoformat(), g.amount, g.linked, g.deposit, accounts, g.employer)


def _steps(steps: Sequence[Step]) -> str:
    return json.dumps([[d.isoformat(), a] for d, a in steps])


def _read_steps(text: str) -> tuple[Step, ...]:
    return tuple((date.fromisoformat(d), float(a)) for d, a in json.loads(text))


def _asset(a: Asset) -> tuple[Any, ...]:
    return (a.name, a.kind, a.currency, a.pace, _steps(a.values))


def _loan(n: Loan) -> tuple[Any, ...]:
    t = n.track
    rate = (t.kind.value, t.rate, t.linked, t.reset_months, t.repayment.value)
    return (n.name, n.day.isoformat(), t.amount, t.months, *rate, _steps(n.balances))


def _award(a: Award) -> tuple[Any, ...]:
    return (
        a.kind,
        a.symbol,
        a.day.isoformat(),
        a.units,
        a.price,
        a.vest_years,
        a.cliff_months,
        a.vest_every,
        a.sold,
        a.saved.isoformat(),
    )


class LedgerStore:
    """Thread-safe (one lock) access to the ledger's tables."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        self._clock = clock
        with self._lock, self._conn:
            for statement in (
                *SCHEMA,
                *SCHEMA_V7,
                *SCHEMA_V8,
                *SCHEMA_V10,
                *SCHEMA_V12,
                *SCHEMA_V13,
                *SCHEMA_V14,
                *SCHEMA_V15,
                *SCHEMA_V17,
                *SCHEMA_V18,
                *SCHEMA_V19,
                *SCHEMA_V21,
            ):
                self._conn.execute(statement)

    def close(self) -> None:
        self._conn.close()

    # Accounts

    def accounts(self) -> list[AccountRow]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, name, currency, kind FROM ledger_accounts ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [AccountRow(*r) for r in rows]

    def add_account(self, name: str, currency: Currency, kind: str) -> AccountRow:
        try:
            with self._lock, self._conn:
                cur = self._conn.execute(
                    "INSERT INTO ledger_accounts (name, currency, kind, created) "
                    "VALUES (?, ?, ?, ?)",
                    (name, currency, kind, self._clock()),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateNameError(name) from exc
        return AccountRow(int(cur.lastrowid or 0), name, currency, kind)

    def delete_account(self, account_id: int) -> bool:
        """The account with its transactions and imports; False when there is none. The account
        dimension's targets (kept by name) go too when they name it: without its line they no
        longer sum to 100, and a plan on them would sell the rest. A goal goes on with its other
        accounts, and with no deposit when there is none."""
        with self._lock, self._conn:
            name = self._conn.execute(
                "SELECT name FROM ledger_accounts WHERE id = ?", (account_id,)
            ).fetchone()
            row = self._conn.execute(
                "SELECT weights FROM ledger_targets WHERE dimension = 'account'"
            ).fetchone()
            if name is not None and row is not None and name[0] in json.loads(row[0]):
                self._conn.execute("DELETE FROM ledger_targets WHERE dimension = 'account'")
            for goal_id, raw in self._conn.execute(
                "SELECT id, accounts FROM ledger_goals"
            ).fetchall():
                kept = [a for a in json.loads(raw) if a != account_id]
                self._conn.execute(
                    "UPDATE ledger_goals SET accounts = ?, deposit = deposit * ? WHERE id = ?",
                    (json.dumps(kept), bool(kept), goal_id),
                )
            gone = self._conn.execute("DELETE FROM ledger_accounts WHERE id = ?", (account_id,))
            for table in (
                "ledger_transactions",
                "ledger_imports",
                "ledger_baskets",
                "ledger_account_terms",
                "ledger_withholding",
                "ledger_us_brokers",
                "ledger_answers",
            ):
                self._conn.execute(
                    f"DELETE FROM {table} WHERE account_id = ?",  # noqa: S608 - fixed names
                    (account_id,),
                )
            self._drop_edits()
        return gone.rowcount > 0

    # Transactions

    def _all(self) -> list[Txn]:
        rows = self._conn.execute(f"SELECT {_COLUMNS} FROM ledger_transactions").fetchall()  # noqa: S608
        return [_txn(r) for r in rows]

    def transactions(self) -> list[Txn]:
        with self._lock:
            return self._all()

    def added_since(self, since: float) -> list[Txn]:
        """The transactions typed or imported after ``since`` (UTC s), newest first (UT5)."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT {_COLUMNS} FROM ledger_transactions WHERE created > ? "  # noqa: S608
                "ORDER BY created DESC, id DESC",
                (since,),
            ).fetchall()
        return [_txn(r) for r in rows]

    def add(
        self,
        txns: Sequence[Txn],
        check: Check,
        imported: tuple[int, str, dict[str, object]] | None = None,
        words: Words | None = None,
    ) -> tuple[list[int], int | None]:
        """Write ``txns`` (their ids ignored; a deleted row of an import that is put back has its
        import and what its file gave) once ``check`` passes on every transaction with them;
        ``imported`` (account, file name, mapping) records them as one import, and ``words`` is
        saved with them or not at all. The new ids, and the import's."""
        with self._lock:
            check([*self._all(), *txns])
            with self._conn:
                import_id: int | None = None
                if imported is not None:
                    account, file_name, mapping = imported
                    cur = self._conn.execute(
                        "INSERT INTO ledger_imports (account_id, created, file_name, mapping, rows)"
                        " VALUES (?, ?, ?, ?, ?)",
                        (account, self._clock(), file_name, json.dumps(mapping), len(txns)),
                    )
                    import_id = int(cur.lastrowid or 0)
                ids = [self._insert(t, import_id or t.import_id) for t in txns]
                if words is not None:
                    if words.thesis is not None:
                        self._insert_thesis(words.trade[2], *words.thesis)
                    if words.said:
                        self._update_answer(words.trade, words.said)
        return ids, import_id

    def _insert(self, t: Txn, import_id: int | None) -> int:
        """A row of an import was added when its import was, also when a deleted one is put back:
        Today does not show it as new."""
        cur = self._conn.execute(
            "INSERT INTO ledger_transactions (account_id, day, kind, currency, symbol, units, "
            "amount, fee, tax, ratio, to_currency, to_amount, value_date, note, import_id, created)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,"
            " COALESCE((SELECT created FROM ledger_imports WHERE id = ?), ?))",
            (*_values(t), import_id, import_id, self._clock()),
        )
        txn_id = int(cur.lastrowid or 0)
        self._keep_imported(replace(t, id=txn_id, import_id=import_id))
        return txn_id

    def change(
        self,
        t: Txn,
        check: Check,
        said: Mapping[str, str | bool | None],
        restore: Mapping[TradeKey, Answer],
    ) -> tuple[Txn, dict[TradeKey, Answer]] | None:
        """Put ``t`` in the place of the transaction of its id once ``check`` passes with it (UI2),
        and what was said of its trade moves with it; None when there is none. Its import and when
        it was added stay, and a row of an import keeps what its file gave. ``said``: what
        :meth:`save_answer` takes, of the trade as it is now. With the row comes what was said until
        now of the trade it was and of the one it is: an Undo gives both back as ``restore``."""
        with self._lock:
            every = self._all()
            before = next((x for x in every if x.id == t.id), None)
            if before is None:
                return None
            check([t if x.id == t.id else x for x in every])
            if before.import_id is not None:
                gave = before.as_imported or before
                changed = (same(gave), gave.note) != (same(t), t.note)
                t = replace(t, import_id=before.import_id, as_imported=gave if changed else None)
            old, new = _trade(before), _trade(t)
            words = self._answers()
            was = {k: words.get(k, ("", None)) for k in (old, new) if k is not None}
            with self._conn:
                self._conn.execute(
                    "UPDATE ledger_transactions SET account_id = ?, day = ?, kind = ?, "
                    "currency = ?, symbol = ?, units = ?, amount = ?, fee = ?, tax = ?, "
                    "ratio = ?, to_currency = ?, to_amount = ?, value_date = ?, note = ? "
                    "WHERE id = ?",
                    (*_values(t), t.id),
                )
                self._keep_imported(t)
                if old is not None and new is not None and old != new:
                    self._move_answer(old, new, {_trade(x) for x in every if x.id != t.id})
                if said and new is not None:
                    self._update_answer(new, said)
                for key in was.keys() & restore.keys():
                    reason, as_written = restore[key]
                    self._drop_answer(key)
                    if reason or as_written is not None:
                        self._update_answer(key, {"reason": reason, "as_written": as_written})
        return t, was

    def _keep_imported(self, t: Txn) -> None:
        """What the file of the saved ``t`` gave, while it is not that."""
        self._conn.execute("DELETE FROM ledger_edits WHERE txn_id = ?", (t.id,))
        if t.as_imported is not None:
            self._conn.execute(
                "INSERT INTO ledger_edits (txn_id, imported) VALUES (?, ?)",
                (t.id, json.dumps([t.id, *_values(t.as_imported), t.import_id])),
            )

    def _move_answer(self, old: TradeKey, new: TradeKey, others: set[TradeKey | None]) -> None:
        """What was said of the trade ``old`` to ``new``. The ``others`` are the trades of the
        other transactions, which keep their words: at a ``new`` with none, what is left is of a
        deleted trade, and an ``old`` with none is no more."""
        if new not in others:
            self._drop_answer(new)
        self._conn.execute(
            "INSERT OR IGNORE INTO ledger_answers "
            "(account_id, day, symbol, side, reason, as_written) "
            "SELECT ?, ?, ?, ?, reason, as_written FROM ledger_answers "
            "WHERE account_id = ? AND day = ? AND symbol = ? AND side = ?",
            (*_answer_key(new), *_answer_key(old)),
        )
        if old not in others:
            self._drop_answer(old)

    def _drop_answer(self, trade: TradeKey) -> None:
        self._conn.execute(
            "DELETE FROM ledger_answers WHERE account_id = ? AND day = ? AND symbol = ? "
            "AND side = ?",
            _answer_key(trade),
        )

    def _drop_edits(self) -> None:
        """What a deleted transaction's file gave goes with it."""
        self._conn.execute(
            "DELETE FROM ledger_edits WHERE txn_id NOT IN (SELECT id FROM ledger_transactions)"
        )

    def delete(self, txn_id: int, check: Check) -> bool:
        """Delete a transaction once ``check`` passes without it; False when there is none."""
        with self._lock:
            every = self._all()
            if all(t.id != txn_id for t in every):
                return False
            check([t for t in every if t.id != txn_id])
            with self._conn:
                self._conn.execute("DELETE FROM ledger_transactions WHERE id = ?", (txn_id,))
                self._drop_edits()
        return True

    # Imports

    def imports(self) -> list[ImportRow]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, account_id, created, file_name, rows FROM ledger_imports "
                "ORDER BY id DESC"
            ).fetchall()
        return [ImportRow(*r) for r in rows]

    def undo_import(self, import_id: int, check: Check) -> bool:
        """Delete an import's rows and its record once ``check`` passes without them."""
        with self._lock:
            found = self._conn.execute(
                "SELECT 1 FROM ledger_imports WHERE id = ?", (import_id,)
            ).fetchone()
            if found is None:
                return False
            check([t for t in self._all() if t.import_id != import_id])
            with self._conn:
                self._conn.execute(
                    "DELETE FROM ledger_transactions WHERE import_id = ?", (import_id,)
                )
                self._conn.execute("DELETE FROM ledger_imports WHERE id = ?", (import_id,))
                self._drop_edits()
        return True

    # Column mappings

    def mappings(self) -> dict[str, dict[str, object]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT name, mapping FROM ledger_mappings ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return {str(n): json.loads(m) for n, m in rows}

    def save_mapping(self, name: str, mapping: dict[str, object]) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_mappings (name, mapping, updated) VALUES (?, ?, ?) "
                "ON CONFLICT (name) DO UPDATE SET mapping = excluded.mapping, "
                "updated = excluded.updated",
                (name, json.dumps(mapping), self._clock()),
            )

    def delete_mapping(self, name: str) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_mappings WHERE name = ?", (name,))
        return gone.rowcount > 0

    # Baskets (XY13)

    def baskets(self) -> dict[int, BasketRow]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT account_id, members, cash, fee_balance, fee_deposit, hedged "
                "FROM ledger_baskets"
            ).fetchall()
        return {
            int(r[0]): BasketRow(
                int(r[0]), [(str(m), float(w)) for m, w in json.loads(r[1])], *map(float, r[2:])
            )
            for r in rows
        }

    def save_basket(self, b: BasketRow) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_baskets (account_id, members, cash, fee_balance, fee_deposit, "
                "hedged, updated) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (account_id) DO UPDATE "
                "SET members = excluded.members, cash = excluded.cash, "
                "fee_balance = excluded.fee_balance, fee_deposit = excluded.fee_deposit, "
                "hedged = excluded.hedged, updated = excluded.updated",
                (
                    b.account_id,
                    json.dumps(b.members),
                    b.cash,
                    b.fee_balance,
                    b.fee_deposit,
                    b.hedged,
                    self._clock(),
                ),
            )

    def delete_basket(self, account_id: int) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute(
                "DELETE FROM ledger_baskets WHERE account_id = ?", (account_id,)
            )
        return gone.rowcount > 0

    # The user's own prices (XY13)

    def prices(self) -> dict[str, list[tuple[date, float]]]:
        """Each symbol's typed prices, oldest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT symbol, day, price FROM ledger_prices ORDER BY symbol, day"
            ).fetchall()
        out: dict[str, list[tuple[date, float]]] = {}
        for symbol, day, price in rows:
            out.setdefault(str(symbol), []).append((date.fromisoformat(day), float(price)))
        return out

    def set_price(self, symbol: str, day: date, price: float) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_prices (symbol, day, price) VALUES (?, ?, ?) "
                "ON CONFLICT (symbol, day) DO UPDATE SET price = excluded.price",
                (symbol, day.isoformat(), price),
            )

    def set_prices(self, symbol: str, prices: Mapping[date, float | None]) -> None:
        """Each day's price at once, or none of them (None: that day has none any more)."""
        rows = [(symbol, d.isoformat(), p) for d, p in prices.items()]
        with self._lock, self._conn:
            self._conn.executemany(
                "DELETE FROM ledger_prices WHERE symbol = ? AND day = ?", [r[:2] for r in rows]
            )
            self._conn.executemany(
                "INSERT INTO ledger_prices (symbol, day, price) VALUES (?, ?, ?)",
                [r for r in rows if r[2] is not None],
            )

    def delete_price(self, symbol: str, day: date) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute(
                "DELETE FROM ledger_prices WHERE symbol = ? AND day = ?", (symbol, day.isoformat())
            )
        return gone.rowcount > 0

    # Account terms, targets and the carried loss (XY14, XY15)

    def terms(self) -> dict[int, TermsRow]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT account_id, fee_min, fee_pct, tax_exempt, withheld, "
                "account_id IN (SELECT account_id FROM ledger_us_brokers) "
                "FROM ledger_account_terms LEFT JOIN ledger_withholding USING (account_id)"
            ).fetchall()

        def flag(value: int | None) -> bool | None:
            return None if value is None else bool(value)

        return {
            int(r[0]): TermsRow(float(r[1]), float(r[2]), flag(r[3]), flag(r[4]), bool(r[5]))
            for r in rows
        }

    def save_terms(self, account_id: int, t: TermsRow) -> None:
        exempt = None if t.tax_exempt is None else int(t.tax_exempt)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_account_terms (account_id, fee_min, fee_pct, tax_exempt) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (account_id) DO UPDATE SET "
                "fee_min = excluded.fee_min, fee_pct = excluded.fee_pct, "
                "tax_exempt = excluded.tax_exempt",
                (account_id, t.fee_min, t.fee_pct, exempt),
            )
            self._conn.execute("DELETE FROM ledger_withholding WHERE account_id = ?", (account_id,))
            if t.tax_withheld is not None:
                self._conn.execute(
                    "INSERT INTO ledger_withholding (account_id, withheld) VALUES (?, ?)",
                    (account_id, int(t.tax_withheld)),
                )
            self._conn.execute("DELETE FROM ledger_us_brokers WHERE account_id = ?", (account_id,))
            if t.us_broker:
                self._conn.execute("INSERT INTO ledger_us_brokers VALUES (?)", (account_id,))

    def guard_state(self) -> str | None:
        """The guard's saved state (JSON), None before its first check (RM4)."""
        with self._lock:
            row = self._conn.execute("SELECT state FROM ledger_guard").fetchone()
        return None if row is None else str(row[0])

    def save_guard_state(self, state: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_guard (id, state) VALUES (1, ?) "
                "ON CONFLICT (id) DO UPDATE SET state = excluded.state",
                (state,),
            )

    def targets(self) -> dict[str, TargetsRow]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT dimension, weights, active FROM ledger_targets"
            ).fetchall()
        return {
            str(r[0]): TargetsRow(
                {str(k): float(v) for k, v in json.loads(r[1]).items()}, bool(r[2])
            )
            for r in rows
        }

    def save_targets(self, dimension: str, weights: dict[str, float], active: bool) -> None:
        """One dimension's set; an active set makes every other inactive."""
        with self._lock, self._conn:
            if active:
                self._conn.execute("UPDATE ledger_targets SET active = 0")
            self._conn.execute(
                "INSERT INTO ledger_targets (dimension, weights, active, updated) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (dimension) DO UPDATE SET "
                "weights = excluded.weights, active = excluded.active, updated = excluded.updated",
                (dimension, json.dumps(weights), int(active), self._clock()),
            )

    def delete_targets(self, dimension: str) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute(
                "DELETE FROM ledger_targets WHERE dimension = ?", (dimension,)
            )
        return gone.rowcount > 0

    def carried_loss(self) -> tuple[float, int] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT amount, year FROM ledger_carried_loss WHERE id = 1"
            ).fetchone()
        return None if row is None else (float(row[0]), int(row[1]))

    def set_carried_loss(self, amount: float, year: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_carried_loss (id, amount, year) VALUES (1, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET amount = excluded.amount, year = excluded.year",
                (amount, year),
            )

    def delete_carried_loss(self) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_carried_loss WHERE id = 1")
        return gone.rowcount > 0

    # The half-years reported to the Tax Authority (RM3)

    def advances(self) -> dict[tuple[int, int], float | None]:
        """Each (year, half) marked as reported, with the advance paid; None: not typed."""
        with self._lock:
            rows = self._conn.execute("SELECT year, half, paid FROM ledger_advances").fetchall()
        return {(int(r[0]), int(r[1])): None if r[2] is None else float(r[2]) for r in rows}

    def save_advance(self, year: int, half: int, paid: float | None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO ledger_advances (year, half, paid, updated) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (year, half) DO UPDATE SET paid = excluded.paid, "
                "updated = excluded.updated",
                (year, half, paid, self._clock()),
            )

    def delete_advance(self, year: int, half: int) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute(
                "DELETE FROM ledger_advances WHERE year = ? AND half = ?", (year, half)
            )
        return gone.rowcount > 0

    # What each security is to the tax (RM0)

    def issuers(self) -> dict[str, Issuer]:
        """The symbols the user confirmed or set."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT symbol, kind, country FROM ledger_securities"
            ).fetchall()
        return {str(r[0]): Issuer(cast("IssuerKind", r[1]), cast("Country", r[2])) for r in rows}

    def save_issuers(self, issuers: Mapping[str, Issuer]) -> None:
        """Those given; the others stay."""
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT INTO ledger_securities (symbol, kind, country, updated) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (symbol) DO UPDATE SET kind = excluded.kind, "
                "country = excluded.country, updated = excluded.updated",
                [(s, i.kind, i.country, self._clock()) for s, i in issuers.items()],
            )

    # What stands for a holding before it had prices (RM5)

    def stand_ins(self) -> dict[str, tuple[str, str]]:
        """The (symbol, how) the user picked for each holding."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT symbol, stand_in, how FROM ledger_stand_ins"
            ).fetchall()
        return {str(r[0]): (str(r[1]), str(r[2])) for r in rows}

    def save_stand_in(self, symbol: str, stand_in: str, how: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO ledger_stand_ins (symbol, stand_in, how, updated) "
                "VALUES (?, ?, ?, ?)",
                (symbol, stand_in, how, self._clock()),
            )

    def delete_stand_in(self, symbol: str) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_stand_ins WHERE symbol = ?", (symbol,))
        return gone.rowcount > 0

    # What each fund charges a year (RM8)

    def fund_fees(self) -> dict[str, float]:
        """The percent the user confirmed or typed for each fund."""
        with self._lock:
            rows = self._conn.execute("SELECT symbol, fee_pct FROM ledger_fund_fees").fetchall()
        return {str(r[0]): float(r[1]) for r in rows}

    def save_fund_fees(self, fees: Mapping[str, float | None]) -> None:
        """Those given (None: forgotten, so the suggestion is back); the others stay."""
        with self._lock, self._conn:
            self._conn.executemany(
                "DELETE FROM ledger_fund_fees WHERE symbol = ?", [(s,) for s in fees]
            )
            self._conn.executemany(
                "INSERT INTO ledger_fund_fees (symbol, fee_pct, updated) VALUES (?, ?, ?)",
                [(s, fee, self._clock()) for s, fee in fees.items() if fee is not None],
            )

    # Theses, the user's own rules and what the user said of a trade (RM9)

    def theses(self) -> dict[str, list[ThesisRow]]:
        """Each symbol's versions, oldest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT symbol, written, why, sell_when, review FROM ledger_theses ORDER BY id"
            ).fetchall()
        out: dict[str, list[ThesisRow]] = {}
        for symbol, written, why, sell_when, review in rows:
            row = ThesisRow(written, why, sell_when, date.fromisoformat(review))
            out.setdefault(symbol, []).append(row)
        return out

    def add_thesis(self, symbol: str, why: str, sell_when: str, review: date) -> None:
        with self._lock, self._conn:
            self._insert_thesis(symbol, why, sell_when, review)

    def _insert_thesis(self, symbol: str, why: str, sell_when: str, review: date) -> None:
        self._conn.execute(
            "INSERT INTO ledger_theses (symbol, written, why, sell_when, review) "
            "VALUES (?, ?, ?, ?, ?)",
            (symbol, self._clock(), why, sell_when, review.isoformat()),
        )

    def delete_thesis(self, symbol: str) -> bool:
        """Every version of it."""
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_theses WHERE symbol = ?", (symbol,))
        return gone.rowcount > 0

    def rules(self) -> dict[str, list[tuple[float, float | None]]]:
        """Each rule's versions, oldest first: when (UTC s) and its value (None: off)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT rule, written, value FROM ledger_rules ORDER BY id"
            ).fetchall()
        out: dict[str, list[tuple[float, float | None]]] = {}
        for rule, written, value in rows:
            out.setdefault(rule, []).append((written, value))
        return out

    def save_rule(self, rule: str, value: float | None) -> None:
        """A new version, unless it is as it was."""
        with self._lock, self._conn:
            last = self._conn.execute(
                "SELECT value FROM ledger_rules WHERE rule = ? ORDER BY id DESC LIMIT 1", (rule,)
            ).fetchone()
            if (None if last is None else last[0]) != value:
                self._conn.execute(
                    "INSERT INTO ledger_rules (rule, value, written) VALUES (?, ?, ?)",
                    (rule, value, self._clock()),
                )

    def answers(self) -> dict[TradeKey, Answer]:
        """What was said, by trade."""
        with self._lock:
            return self._answers()

    def _answers(self) -> dict[TradeKey, Answer]:
        rows = self._conn.execute(
            "SELECT account_id, day, symbol, side, reason, as_written FROM ledger_answers"
        ).fetchall()
        return {
            (r[0], date.fromisoformat(r[1]), r[2], r[3]): (r[4], None if r[5] is None else r[5] > 0)
            for r in rows
        }

    def save_answer(self, trade: TradeKey, said: Mapping[str, str | bool | None]) -> None:
        """What is in ``said`` (``reason``, ``as_written``); the other stays."""
        with self._lock, self._conn:
            self._update_answer(trade, said)

    def _update_answer(self, trade: TradeKey, said: Mapping[str, str | bool | None]) -> None:
        key = _answer_key(trade)
        self._conn.execute(
            "INSERT OR IGNORE INTO ledger_answers (account_id, day, symbol, side) "
            "VALUES (?, ?, ?, ?)",
            key,
        )
        for column in ("reason", "as_written"):
            if column in said:
                self._conn.execute(
                    f"UPDATE ledger_answers SET {column} = ? "  # noqa: S608 - fixed names
                    "WHERE account_id = ? AND day = ? AND symbol = ? AND side = ?",
                    (said[column], *key),
                )

    # The employer's shares (RM10)

    def awards(self) -> list[Award]:
        """By their days."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, {_AWARD} FROM ledger_awards ORDER BY day, id"  # noqa: S608
            ).fetchall()
        day = date.fromisoformat
        return [Award(r[0], r[1], r[2], day(r[3]), *r[4:-1], saved=day(r[-1])) for r in rows]

    def add_awards(self, awards: Sequence[Award]) -> None:
        """Written together, their ids ignored."""
        with self._lock, self._conn:
            self._conn.executemany(
                f"INSERT INTO ledger_awards ({_AWARD}) "  # noqa: S608 - fixed names
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [_award(a) for a in awards],
            )

    def save_award(self, a: Award) -> bool:
        """In place of the award of its id; False when there is none."""
        with self._lock, self._conn:
            done = self._conn.execute(
                f"UPDATE ledger_awards SET ({_AWARD}) = "  # noqa: S608 - fixed names
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?) WHERE id = ?",
                (*_award(a), a.id),
            )
        return done.rowcount > 0

    def delete_award(self, award_id: int) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_awards WHERE id = ?", (award_id,))
        return gone.rowcount > 0

    # The goals (RM10)

    def goals(self) -> list[Goal]:
        """By their days."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, {_GOAL} FROM ledger_goals ORDER BY day, id"  # noqa: S608
            ).fetchall()
        return [
            Goal(
                r[0],
                r[1],
                date.fromisoformat(r[2]),
                r[3],
                bool(r[4]),
                r[5],
                tuple(json.loads(r[6])),
                bool(r[7]),
            )
            for r in rows
        ]

    def add_goal(self, g: Goal) -> None:
        """Its id is ignored."""
        with self._lock, self._conn:
            self._conn.execute(
                f"INSERT INTO ledger_goals ({_GOAL}) VALUES (?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
                _goal(g),
            )

    def save_goal(self, g: Goal) -> bool:
        """In place of the goal of its id; False when there is none."""
        with self._lock, self._conn:
            done = self._conn.execute(
                f"UPDATE ledger_goals SET ({_GOAL}) = (?, ?, ?, ?, ?, ?, ?) "  # noqa: S608
                "WHERE id = ?",
                (*_goal(g), g.id),
            )
        return done.rowcount > 0

    def delete_goal(self, goal_id: int) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute("DELETE FROM ledger_goals WHERE id = ?", (goal_id,))
        return gone.rowcount > 0

    # Assets, loans and the mortgage's balances (DH4)

    def assets(self) -> list[Asset]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, {_ASSET} FROM ledger_assets ORDER BY name COLLATE NOCASE, id"  # noqa: S608
            ).fetchall()
        return [Asset(*r[:-1], values=_read_steps(r[-1])) for r in rows]

    def loans(self) -> list[Loan]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT id, {_LOAN} FROM ledger_loans ORDER BY name COLLATE NOCASE, id"  # noqa: S608
            ).fetchall()
        return [
            Loan(
                r[0],
                r[1],
                date.fromisoformat(r[2]),
                Track(
                    r[3],
                    r[4],
                    RateKind(r[5]),
                    r[6],
                    bool(r[7]),
                    r[8],
                    Repayment(r[9]),
                ),
                _read_steps(r[10]),
            )
            for r in rows
        ]

    def save_worth(self, item: Asset | Loan) -> bool:
        """An asset or a loan in place of the one of its id (0: a new one); False when there is
        none."""
        table, names, row = (
            ("ledger_assets", _ASSET, _asset(item))
            if isinstance(item, Asset)
            else ("ledger_loans", _LOAN, _loan(item))
        )
        marks = ", ".join("?" * len(row))
        with self._lock, self._conn:
            if item.id == 0:
                self._conn.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", row)  # noqa: S608
                return True
            done = self._conn.execute(
                f"UPDATE {table} SET ({names}) = ({marks}) WHERE id = ?",  # noqa: S608
                (*row, item.id),
            )
        return done.rowcount > 0

    def delete_worth(self, table: Literal["ledger_assets", "ledger_loans"], item_id: int) -> bool:
        with self._lock, self._conn:
            gone = self._conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))  # noqa: S608
        return gone.rowcount > 0

    def mortgage_balances(self, apartment: str) -> dict[Step, tuple[Step, ...]]:
        """The bank's, typed for one of the Planner's apartments, by the mortgage's first day and
        amount."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT day, amount, balances FROM ledger_mortgages WHERE apartment = ?",
                (apartment,),
            ).fetchall()
        return {(date.fromisoformat(d), a): _read_steps(b) for d, a, b in rows}

    def save_mortgage_balances(
        self, apartment: str, mortgage: Step, balances: Sequence[Step]
    ) -> None:
        key = (apartment, mortgage[0].isoformat(), mortgage[1])
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM ledger_mortgages WHERE apartment = ? AND day = ? AND amount = ?", key
            )
            if balances:
                self._conn.execute(
                    "INSERT INTO ledger_mortgages (apartment, day, amount, balances) "
                    "VALUES (?, ?, ?, ?)",
                    (*key, _steps(balances)),
                )
