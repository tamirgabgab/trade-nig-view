"""``app.data.ics`` (SA1): RFC 5545's line ends, folding at 75 octets, text escaping, all-day
events with an exclusive end, timed events in UTC across daylight saving, and a stable UID."""

from __future__ import annotations

from datetime import UTC, date, datetime

from hypothesis import given
from hypothesis import strategies as st

from app.data.ics import IcsEvent, escape, fold, to_ics

STAMP = datetime(2026, 12, 18, 9, 30, tzinfo=UTC)


def _unfold(text: str) -> list[str]:
    return text.replace("\r\n ", "").split("\r\n")


def test_escapes_backslash_semicolon_comma_and_new_lines() -> None:
    assert escape("a\\b;c,d\ne\r\nf") == "a\\\\b\\;c\\,d\\ne\\nf"


@given(st.text(min_size=0, max_size=400))
def test_folding_keeps_every_line_within_75_octets_and_unfolds_back(text: str) -> None:
    line = "SUMMARY:" + text.replace("\r", "").replace("\n", "")
    folded = fold(line)
    assert all(len(part.encode("utf-8")) <= 75 for part in folded.split("\r\n"))
    assert folded.replace("\r\n ", "") == line


def test_folding_never_cuts_a_hebrew_character() -> None:
    line = "SUMMARY:" + "מחכה לדוח " * 20
    for part in fold(line).split("\r\n"):
        part.encode("utf-8").decode("utf-8")  # a cut character would not decode
        assert len(part.encode("utf-8")) <= 75


def test_an_all_day_event_ends_the_next_day_and_a_uid_is_its_day_kind_and_symbol() -> None:
    text = to_ics([IcsEvent(date(2026, 12, 31), "earnings", "AAPL", "AAPL earnings")], STAMP)
    lines = _unfold(text)
    assert text.endswith("\r\n")
    assert "\n" not in text.replace("\r\n", "")
    assert lines[0] == "BEGIN:VCALENDAR"
    assert "END:VCALENDAR" in lines
    assert "DTSTART;VALUE=DATE:20261231" in lines
    assert "DTEND;VALUE=DATE:20270101" in lines
    assert "UID:20261231-earnings-AAPL@chartlab" in lines
    assert "DTSTAMP:20261218T093000Z" in lines
    assert "SUMMARY:AAPL earnings" in lines


def test_a_timed_event_is_written_in_utc_on_either_side_of_daylight_saving() -> None:
    events = [
        IcsEvent(
            date(2026, 11, 27), "early_close", None, "Early close", "13:00", source="nyse"
        ),  # NY, EST
        IcsEvent(
            date(2026, 7, 2), "early_close", None, "Early close", "13:00", source="nyse"
        ),  # NY, EDT
        IcsEvent(
            date(2026, 11, 23), "boi_rate", None, "BoI rate decision", "16:00", source="boi"
        ),  # IST
        IcsEvent(
            date(2026, 7, 6), "boi_rate", None, "BoI rate decision", "16:00", source="boi"
        ),  # IDT
    ]
    lines = _unfold(to_ics(events, STAMP))
    starts = [line for line in lines if line.startswith("DTSTART")]
    assert starts == [
        "DTSTART:20261127T180000Z",
        "DTSTART:20260702T170000Z",
        "DTSTART:20261123T140000Z",
        "DTSTART:20260706T130000Z",
    ]
    assert "DTEND:20261127T183000Z" in lines
    assert "UID:20261123-boi_rate-market@chartlab" in lines


def test_the_text_fields_are_escaped() -> None:
    event = IcsEvent(date(2026, 1, 5), "dividend", "X", "X dividend", note="$0.26 a share, paid")
    assert "DESCRIPTION:$0.26 a share\\, paid" in _unfold(to_ics([event], STAMP))
