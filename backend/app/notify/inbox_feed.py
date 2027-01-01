"""The backend's events as notification centre messages (UT4, ADR 0189): the alerts' and watchers'
firings, the follow-ups' check-ins and exits, the paper accounts' notes and a failed backup, each
with where it happened. Writing never fails the caller: the centre is a record, not a step."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from app.agent.service import Note
from app.data.alerts import Alert, Fired
from app.data.follow_ups import Line
from app.ledger.guard import Said
from app.phone.pairing import Event
from app.storage.inbox import Inbox, Link, NewMessage

logger = logging.getLogger(__name__)


def firings(rang: Sequence[tuple[Fired, Alert]]) -> list[NewMessage]:
    """One message a firing, on its symbol's chart."""
    return [
        NewMessage(
            kind="watcher" if alert.rule.kind == "watcher" else "alert",
            title=fired.title[:500],  # a watcher's title lists its rows' values
            body="It rang after ChartLab was closed at its time" if fired.late else "",
            link=Link(symbol=fired.symbol),
            key=f"alert:{fired.seq}",
            created=fired.time,
        )
        for fired, alert in rang
    ]


def follow_ups(lines: Sequence[Line]) -> list[NewMessage]:
    """The follow-ups' (key, when, text, symbol) lines: the text's first line is the title, the
    trade on the Alerts tab's Follow-ups."""
    return [
        NewMessage(
            kind="follow_up",
            title=text.split("\n", 1)[0][:500],
            body=text.split("\n", 1)[1][:2000] if "\n" in text else "",
            link=Link(symbol=symbol, tab="alerts"),
            key=f"follow:{key}",
            created=at,
        )
        for key, at, text, symbol in lines
    ]


def notes(made: Sequence[Note]) -> list[NewMessage]:
    """The paper accounts' notes (fills, a band, a stop, the kill switch, a board's change)."""
    return [
        NewMessage(
            kind="account",
            title=n.title[:500],
            body=n.body[:2000],
            link=Link(view="agents"),
            key=f"note:{n.seq}",
        )
        for n in made
    ]


def portfolio(said: Sequence[Said]) -> list[NewMessage]:
    """The real portfolio's rules that were crossed (RM4), on the page's tab that shows them."""
    return [
        NewMessage(
            kind="portfolio",
            title=s.title,
            body=s.body[:2000],
            link=Link(view="portfolio", tab="holdings" if s.rule == "health" else "risk"),
            key=s.key,
        )
        for s in said
    ]


def backup(text: str, day: str) -> list[NewMessage]:
    """A failed backup, once a ``day``: the backend tries again every hour."""
    key = f"backup:{day}:{text}"[:128]
    return [NewMessage(kind="backup", title=text[:500], link=Link(settings="storage"), key=key)]


def phone(event: Event, key: str, name: str) -> list[NewMessage]:
    """A phone that was paired, or a code that five wrong tries ended (PH1)."""
    title = f"{name} was paired with ChartLab" if event == "paired" else "A pairing code was ended"
    body = (
        "If it was not you: Settings, Phone, Disconnect."
        if event == "paired"
        else "It was typed wrong five times. Nothing was opened."
    )
    return [
        NewMessage(
            kind="service",
            title=title,
            body=body,
            link=Link(settings="phone"),
            key=f"phone:{event}:{key}",
        )
    ]


def keep(inbox: Inbox, messages: Sequence[NewMessage]) -> None:
    """Write ``messages``, logging (never raising) a failure."""
    try:
        inbox.add(messages)
    except Exception:
        logger.exception("Keeping %d messages in the notification centre failed", len(messages))
