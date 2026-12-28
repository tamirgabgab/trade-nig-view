"""The research universe (QB4, ADR 0148): its files, the members on a day (point in time), the
renames, the load order and the check that a member's bars are its own."""

from __future__ import annotations

import importlib.util
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.config import REPO_ROOT
from app.data.research import COVERED, GROUP, ResearchUniverse, Stay
from app.data.trading_calendar import sessions
from app.data.universe import Universe
from app.models.bars import date_to_ts
from app.models.symbols import SymbolInfo

CONFIG = Path(__file__).resolve().parents[3] / "config"
US1 = SymbolInfo(
    symbol="US1", display="US1", name="One", type="stock", group="Stocks", exchange="NASDAQ"
)
ETF = SymbolInfo(symbol="ETF", display="ETF", name="E", type="etf", group="ETFs", exchange="CBOE")
TASE = SymbolInfo(symbol="T.TA", display="T", name="T", type="etf", group="TA", exchange="TASE")


def write(folder: Path, members: str, current: str = "", renames: str = "") -> Path:
    folder.mkdir(exist_ok=True)
    (folder / "sp500_members.csv").write_text(
        "# S&P 500 membership since 2016-01-01, as of 2020-12-31: a note.\n# another note\n"
        f"ticker,first,last\n{members}"
    )
    (folder / "sp500_current.csv").write_text(
        f"# today's members\nticker,name,sector,industry,cik\n{current}"
    )
    (folder / "renames.csv").write_text(f"# renames\nold,new,date\n{renames}")
    return folder


def universe(folder: Path) -> ResearchUniverse:
    return ResearchUniverse.load(folder, Universe([US1, ETF, TASE]))


@pytest.fixture
def small(tmp_path: Path) -> ResearchUniverse:
    return universe(
        write(
            tmp_path / "r",
            "A,2016-01-01,\nB,2016-01-01,2018-06-30\nB,2019-01-02,\nC,2017-03-01,2019-12-31\n"
            "US1,2016-01-01,\nE1,2016-01-01,\nOLD,2016-01-01,2018-12-31\nNEW,2019-01-01,\n",
            "A,Alpha,Energy,Oil & Gas,123\nB,Beta,Energy,Oil & Gas,\nE1,Epsilon,Utilities,Power,9\n"
            "US1,One,Information Technology,Chips,7\nNEW,Renamed,Utilities,Power,8\n",
            "OLD,NEW,2019-01-01\n",
        )
    )


def test_the_files_give_the_members_their_stays_and_sector(small: ResearchUniverse) -> None:
    assert small.as_of == date(2020, 12, 31)
    assert [m.info.symbol for m in small.members] == ["A", "B", "E1", "US1", "NEW", "C"]
    a, c = small.member("A"), small.member("C")
    assert a is not None
    assert c is not None
    assert (a.info.name, a.info.sector, a.info.industry) == ("Alpha", "Energy", "Oil & Gas")
    assert (a.info.group, a.current) == (GROUP, True)
    assert (c.info.name, c.info.sector, c.current) == (
        "C (a past member of the S&P 500)", None, False,
    )  # fmt: skip
    us1 = small.member("US1")
    assert us1 is not None
    assert us1.info is US1
    assert [e.symbol for e in small.etfs] == ["ETF"]  # a US ETF; not one on the TASE


def test_a_renamed_company_is_one_member_under_its_newest_ticker(small: ResearchUniverse) -> None:
    new = small.member("NEW")
    assert small.member("OLD") is None
    assert new is not None
    assert new.stays == (Stay(date(2016, 1, 1), date(2018, 12, 31)), Stay(date(2019, 1, 1), None))
    assert "NEW" in small.on(date(2017, 5, 1))


def test_the_members_on_a_day(small: ResearchUniverse) -> None:
    assert small.on(date(2016, 1, 4)) == ["A", "B", "E1", "US1", "NEW"]
    assert small.on(date(2018, 7, 2)) == ["A", "E1", "US1", "NEW", "C"]  # B out until 2019
    assert small.on(date(2020, 6, 1)) == ["A", "B", "E1", "US1", "NEW"]  # C left at 2019's end
    assert "C" in small.on(date(2019, 12, 31))  # both days inclusive
    assert "C" not in small.on(date(2017, 2, 28))


def test_the_load_order_takes_one_member_of_each_sector_in_turn_then_the_past(
    small: ResearchUniverse,
) -> None:
    order = [i.symbol for i in small.order()]
    assert order == ["A", "E1", "US1", "B", "NEW", "C"]


def bars_on(days: np.ndarray) -> np.ndarray:
    return days.astype(np.int64) * 86_400


def nyse_days(first: date, last: date) -> np.ndarray:
    calendar, _, _ = sessions("nyse")
    lo, hi = date_to_ts(first) // 86_400, date_to_ts(last) // 86_400
    return calendar[(calendar >= lo) & (calendar <= hi)]


def test_bars_are_its_own_only_when_they_cover_its_sessions_in_the_index(
    small: ResearchUniverse,
) -> None:
    since = date(2016, 1, 1)
    stay = nyse_days(date(2017, 3, 1), date(2019, 12, 31))  # C's sessions
    assert small.uncovered("C", bars_on(stay), since) is None
    enough = stay[: int(np.ceil(COVERED * len(stay)))]
    assert small.uncovered("C", bars_on(enough), since) is None
    short = stay[: int(COVERED * len(stay)) - 1]
    assert "of its sessions in the index" in (small.uncovered("C", bars_on(short), since) or "")
    later = nyse_days(date(2021, 1, 4), date(2021, 6, 30))  # a newer company's bars
    assert small.uncovered("C", bars_on(later), since) is not None
    # Only the sessions from ``since`` count: C's first year missing is fine from 2018.
    assert small.uncovered("C", bars_on(stay[stay >= date_to_ts(date(2018, 1, 1)) // 86_400]),
                           date(2018, 1, 1)) is None  # fmt: skip
    assert small.uncovered("ZZZ", bars_on(later), since) is None  # not a member


def test_a_file_with_other_columns_is_refused(tmp_path: Path) -> None:
    folder = write(tmp_path / "r", "A,2016-01-01,\n")
    (folder / "renames.csv").write_text("old,new\n")
    with pytest.raises(ValueError, match=r"renames\.csv"):
        universe(folder)


def test_the_committed_files() -> None:
    trading = Universe.load(CONFIG / "universe.toml")
    research = ResearchUniverse.load(CONFIG / "research", trading)
    current = [m for m in research.members if m.current]
    assert len(current) == len(research.on(research.as_of)) >= 500
    assert len({m.info.symbol for m in research.members}) == len(research.members)
    assert all(m.info.sector is not None for m in current)
    assert all("." not in m.info.symbol for m in research.members)  # Yahoo's form: BRK-B
    assert all(m.stays[0].first >= date(2016, 1, 1) for m in research.members)
    assert 480 <= len(research.on(date(2016, 1, 4))) <= 510
    etfs = {e.symbol for e in research.etfs}
    assert {"SPY", "XLK", "SMH", "MTUM", "RSP", "TLT", "HYG", "GLD", "UUP"} <= etfs
    assert len(research.order()) == len(research.members)


@st.composite
def stays(draw: st.DrawFn) -> dict[str, list[tuple[int, int | None]]]:
    out: dict[str, list[tuple[int, int | None]]] = {}
    for name in draw(st.lists(st.sampled_from("ABCDEFG"), min_size=1, max_size=5, unique=True)):
        first = draw(st.integers(0, 1500))
        last = draw(st.one_of(st.none(), st.integers(first, 1800)))
        out[name] = [(first, last)]
    return out


def iso(n: int) -> str:
    return (date(2016, 1, 1) + timedelta(days=n)).isoformat()


def as_rows(found: dict[str, list[tuple[int, int | None]]]) -> str:
    return "".join(
        f"{t},{iso(a)},{'' if b is None else iso(b)}\n" for t, ss in found.items() for a, b in ss
    )


@given(found=stays(), later=stays(), probe=st.integers(0, 1800))
def test_the_members_on_a_day_do_not_see_what_came_after_it(
    tmp_path_factory: pytest.TempPathFactory,
    found: dict[str, list[tuple[int, int | None]]],
    later: dict[str, list[tuple[int, int | None]]],
    probe: int,
) -> None:
    """Point in time: the members on day d are the stays that hold d; stays that start after d
    (a later file) change nothing about d."""
    day = date(2016, 1, 1) + timedelta(days=probe)
    expected = sorted(
        t for t, ss in found.items() for a, b in ss if a <= probe and (b is None or probe <= b)
    )
    before = universe(write(tmp_path_factory.mktemp("r"), as_rows(found)))
    assert sorted(before.on(day)) == expected
    after = {k: [(a + probe + 1, None if b is None else b + probe + 1) for a, b in v]
             for k, v in later.items() if k not in found}  # fmt: skip
    grown = universe(write(tmp_path_factory.mktemp("r"), as_rows(found) + as_rows(after)))
    assert sorted(grown.on(day)) == expected


def _script() -> ModuleType:
    path = REPO_ROOT / "scripts" / "research_universe.py"
    spec = importlib.util.spec_from_file_location("research_universe", path)
    assert spec is not None
    assert spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def test_refresh_script_builds_stays_from_snapshots() -> None:
    """The refresh script: the snapshot in force on ``since`` opens the window, a ticker missing
    from a snapshot left the day before it, and a return is a second stay."""
    script = _script()
    snapshots = [
        (date(2015, 6, 1), {"A", "B"}),
        (date(2015, 12, 1), {"A", "B", "C"}),
        (date(2017, 3, 1), {"A", "C"}),
        (date(2018, 1, 2), {"A", "B"}),
        (date(2019, 5, 1), {"A", "B"}),
    ]
    found, as_of = script.stays(snapshots, date(2016, 1, 1))
    assert as_of == date(2019, 5, 1)
    assert found == [
        ("A", date(2016, 1, 1), None),
        ("B", date(2016, 1, 1), date(2017, 2, 28)),
        ("B", date(2018, 1, 2), None),
        ("C", date(2016, 1, 1), date(2018, 1, 1)),
    ]
    assert script.yahoo(" BRK.B") == "BRK-B"


def test_the_nasdaq_100_is_its_file(tmp_path: Path) -> None:
    """MX7: missing, there is no such list; there, a member the app knows keeps its own entry."""
    folder = write(tmp_path / "r", "US1,2016-01-01,\nB,2016-01-01,\n", "B,Beta,Energy,Oil,\n")
    assert universe(folder).nasdaq == ()
    (folder / "nasdaq100_current.csv").write_text(
        "# The Nasdaq-100 as of 2020-12-21, a note.\nticker,name,industry\n"
        "B,Another name,Technology\nUS1,Another name,Technology\nZZ,Zed Holdings,Utilities\n"
    )
    got = universe(folder)
    beta, one, zed = got.nasdaq
    assert got.nasdaq_as_of == date(2020, 12, 21)
    assert (beta.name, beta.sector, one) == ("Beta", "Energy", US1)
    assert (zed.name, zed.group, zed.exchange, zed.sector) == (
        "Zed Holdings", "Utilities", "NASDAQ", None,
    )  # fmt: skip


def test_the_real_nasdaq_100() -> None:
    real = ResearchUniverse.load(CONFIG / "research", Universe.load(CONFIG / "universe.toml"))
    symbols = [s.symbol for s in real.nasdaq]
    assert 95 <= len(symbols) == len(set(symbols)) <= 105
    assert {"AAPL", "GOOGL", "GOOG", "NVDA"} <= set(symbols)
    assert real.nasdaq_as_of is not None


def _page(
    members: int, header: str = "<th>Ticker</th><th>Company</th><th>ICB Industry</th>"
) -> str:
    row = (
        "<tr><td>T{0}.A</td>\n<td><a href='x'>Name &amp; Co {0}</a><sup>[1]</sup></td>"
        "<td>Energy</td></tr>"
    )
    rows = "".join(row.format(k) for k in range(members))
    return (
        "<style>.x{}</style><p>As of December 21, 2026, the index comprised many.</p>"
        f"<table class='w' id=\"constituents\"><tr>{header}</tr>{rows}</table><table></table>"
    )


def test_the_script_reads_wikipedias_list() -> None:
    script = _script()
    found, as_of = script.nasdaq_100(_page(101))
    assert (len(found), as_of) == (101, date(2026, 12, 21))
    assert found[3] == ("T3-A", "Name & Co 3", "Energy")


@pytest.mark.parametrize(
    "page",
    [_page(12), _page(101, "<th>Company</th><th>Ticker</th><th>ICB Industry</th>"),
     _page(101).replace("constituents", "other"), _page(101).replace("As of", "Until"), ""],
    ids=["few", "columns", "no table", "no day", "empty"],
)  # fmt: skip
def test_a_page_that_changed_is_refused(page: str) -> None:
    """The old file stays rather than a list of something else."""
    with pytest.raises(ValueError):  # noqa: PT011 - any of them
        _script().nasdaq_100(page)
