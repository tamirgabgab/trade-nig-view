"""The calendar's events as an iCalendar file (SA1, RFC 5545), for Google Calendar or Outlook.

Each event is one ``VEVENT``:

- a day's event (earnings, a dividend's ex date, a split, a holiday) is all day: ``DTSTART`` and
  ``DTEND`` as ``VALUE=DATE``, the end the next day (RFC 5545 §3.6.1: the end is exclusive);
- an event with a time (an early close, a Bank of Israel decision's publication) starts at that
  local time of its exchange, written in UTC (``...Z``), and lasts Settings > Dates & time's
  minutes (30; DEF12);
- its ``UID`` is the day, kind and symbol, so importing a newer file updates an event instead of
  adding it twice.

Text is escaped (``\\``, ``;``, ``,`` and new lines, §3.3.11), lines end in CRLF and a line longer
than 75 octets is folded (a CRLF and a space, never inside a UTF-8 character, §3.1).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

#: The zone of an event's local ``time``, by kind (the others have none).
_NEW_YORK, _ISRAEL = ZoneInfo("America/New_York"), ZoneInfo("Asia/Jerusalem")
ZONES = {
    "nyse": _NEW_YORK,
    "fed": _NEW_YORK,
    "bls": _NEW_YORK,
    "bea": _NEW_YORK,
    "tase": _ISRAEL,
    "boi": _ISRAEL,
}
FOLD = 75


@dataclass(frozen=True, slots=True)
class IcsEvent:
    day: date
    kind: str
    symbol: str | None
    title: str
    time: str | None = None  # 'HH:MM' local to the source's zone
    note: str | None = None
    source: str = ""


def escape(text: str) -> str:
    """TEXT value escaping (RFC 5545 §3.3.11)."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def fold(line: str) -> str:
    """``line`` folded at 75 octets: each piece after the first starts with a space (its first
    octet counts), and no UTF-8 character is cut."""
    pieces: list[str] = []
    piece, size, limit = "", 0, FOLD
    for char in line:
        n = len(char.encode("utf-8"))
        if size + n > limit:
            pieces.append(piece)
            piece, size, limit = "", 0, FOLD - 1  # the leading space takes one octet
        piece += char
        size += n
    pieces.append(piece)
    return "\r\n ".join(pieces)


def _utc(stamp: datetime) -> str:
    return stamp.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _when(event: IcsEvent, minutes: int) -> list[str]:
    zone = ZONES.get(event.source)
    if event.time is None or zone is None:
        end = event.day + timedelta(days=1)
        return [f"DTSTART;VALUE=DATE:{event.day:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"]
    start = datetime.combine(event.day, time.fromisoformat(event.time), zone)
    return [f"DTSTART:{_utc(start)}", f"DTEND:{_utc(start + timedelta(minutes=minutes))}"]


def to_ics(events: Iterable[IcsEvent], stamp: datetime, minutes: int = 30) -> str:
    """The file: a ``VCALENDAR`` of ``events``, each stamped ``stamp`` (when it was written), an
    event with a time lasting ``minutes``."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ChartLab//Calendar//EN",
        "CALSCALE:GREGORIAN",
        "X-WR-CALNAME:ChartLab",
    ]
    for e in events:
        # The market's of DH3 may share a day and a kind; the others keep the id they had, so a
        # file imported again replaces them.
        whose = e.symbol or ("tase" if e.source == "tase" else "market")
        what = f"-{e.title}".replace(" ", "-") if e.kind == "us_macro" else ""
        uid = f"{e.day:%Y%m%d}-{e.kind}-{whose}{what}@chartlab"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{escape(uid)}",
            f"DTSTAMP:{_utc(stamp)}",
            *_when(e, minutes),
            f"SUMMARY:{escape(e.title)}",
            *([] if e.note is None else [f"DESCRIPTION:{escape(e.note)}"]),
            f"CATEGORIES:{escape(e.kind)}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(fold(line) + "\r\n" for line in lines)
