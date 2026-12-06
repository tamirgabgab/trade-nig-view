"""DT5 by hand (ADR 0126): every rule's PASS and BLOCK, the window on a full and a half day, an exit
only warned, and a list checked as if each passed ticket had filled."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.analysis import pre_trade as pt
from app.models.settings import CheckSettings, SizingSettings
from app.models.symbols import SymbolInfo, SymbolType

NY = ZoneInfo("America/New_York")
SIZING = SizingSettings()  # 10,000: max loss $100, reward:risk 1.5, 15 minutes
CHECK = CheckSettings()  # day $300, 5 trades, 09:45-15:30


def make(exchange: str = "NASDAQ", kind: SymbolType = "stock", symbol: str = "AAPL") -> SymbolInfo:
    return SymbolInfo(symbol=symbol, display=symbol, name=symbol, type=kind, group="G",
                      exchange=exchange)  # fmt: skip


def at(day: str, hhmm: str) -> float:
    return datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=NY).timestamp()


US = make()
NOW = at("2026-12-04", "11:00")  # a Friday


def ticket(**kw: object) -> pt.Ticket:
    args: dict[str, object] = {
        "symbol": "AAPL",
        "side": 1,
        "entry": 100.0,
        "stop": 98.0,
        "target": 104.0,
        "units": 25.0,
        "price_age": 30.0,
        "cap": 1.0,
    }
    args.update(kw)
    return pt.Ticket(**args)  # type: ignore[arg-type]  # the test's own dict of the keywords


def codes(v: pt.Verdict) -> list[str]:
    return [r.code for r in v.reasons if r.block]


def run(
    t: pt.Ticket,
    entries: list[pt.Entry] | None = None,
    now: float = NOW,
    info: SymbolInfo | None = None,
) -> pt.Verdict:
    return pt.check(t, entries or [], info or US, now, 10_000, SIZING, CHECK)


def test_a_clean_ticket_passes() -> None:
    v = run(ticket())  # loss 25 x 2 = 50
    assert v.passed
    assert v.reasons == ()
    assert v.loss == 50
    assert v.day_risk == 50


def test_each_rule_blocks_with_its_fix() -> None:
    assert codes(run(ticket(units=60))) == ["max_loss"]  # 120 > 100
    assert codes(run(ticket(target=102.0))) == ["reward_risk"]  # 1 < 1.5
    assert codes(run(ticket(price_age=16 * 60.0))) == ["price_age"]
    assert codes(run(ticket(price_age=None))) == ["no_price"]
    assert codes(run(ticket(kelly=0.0))) == ["kelly"]
    assert codes(run(ticket(cap=0.25))) == ["ladder"]  # 50 > 25
    assert codes(run(ticket(stop=101.0))) == ["stop_side"]
    assert codes(run(ticket(units=0.0))) == ["size"]
    for reason in run(ticket(units=60, target=102.0)).reasons:
        assert reason.text
        assert reason.fix


def test_the_day() -> None:
    day = [pt.Entry(f"S{i}", 1, 50, 48, 50, True, 100.0) for i in range(2)]
    assert codes(run(ticket(), day)) == []  # 200 + 50 = 250 <= 300
    three = [*day, pt.Entry("S3", 1, 50, 48, 50, True, 100.0)]
    assert codes(run(ticket(), three)) == ["day_risk"]  # 350 > 300
    small = [pt.Entry(f"S{i}", 1, 50, 49.9, 1, True, 0.1) for i in range(5)]
    assert codes(run(ticket(), small)) == ["trades"]  # trade 6 > 5
    held = [pt.Entry("S9", 1, 50, 48, 50, False, 100.0)]  # held from yesterday: not today's
    assert codes(run(ticket(), held)) == []


def test_the_window_on_a_full_and_an_early_close() -> None:
    assert codes(run(ticket(), now=at("2026-12-04", "09:40"))) == ["window"]
    assert codes(run(ticket(), now=at("2026-12-04", "15:31"))) == ["window"]
    assert codes(run(ticket(), now=at("2026-12-04", "15:30"))) == []
    # 2026-11-27, the day after Thanksgiving: the close at 13:00, the window to 12:30
    assert codes(run(ticket(), now=at("2026-11-27", "12:31"))) == ["window"]
    assert codes(run(ticket(), now=at("2026-11-27", "12:29"))) == []
    assert codes(run(ticket(), now=at("2026-12-05", "11:00"))) == ["closed"]  # a Saturday
    coin = run(ticket(symbol="BTC-USD"), now=at("2026-12-05", "03:00"),
               info=make("CRYPTO", "crypto", "BTC-USD"))  # fmt: skip
    assert coin.passed
    future = run(ticket(), info=make("CME", "future"))
    assert future.passed
    assert [r.code for r in future.reasons] == ["window_unchecked"]


def test_duplicates_and_exits() -> None:
    today = [pt.Entry("AAPL", 1, 99, 97, 10, True, 20.0)]
    assert codes(run(ticket(), today)) == ["duplicate"]
    # the other side of a position held: an exit, every reason only a warning
    held = [pt.Entry("AAPL", -1, 99, 101, 10, False, 20.0)]
    v = run(ticket(units=60, price_age=None), held)
    assert v.passed
    assert v.exit
    assert {r.code for r in v.reasons} == {"exit", "max_loss", "no_price"}


def test_correlated_entries_are_one_bet() -> None:
    held = [pt.Entry("MSFT", 1, 300, 297, 20, False, 60.0)]
    # 50 + 0.9 x 60 = 104 > 100
    v = run(ticket(rho=(0.9,)), held)
    assert codes(v) == ["correlated"]
    assert v.correlated == pytest.approx(104)
    assert codes(run(ticket(rho=(-0.9,)), held)) == []  # a hedge adds nothing


def test_a_list_fills_each_passed_ticket() -> None:
    a = ticket(symbol="A", units=50)  # 100
    b = ticket(symbol="B", units=50)
    c = ticket(symbol="C", units=40)  # 280
    d = ticket(symbol="A", units=10)  # A again, the same side: a duplicate (300 is in the day)
    rho = [[0.0] * 4 for _ in range(4)]
    infos = [make(symbol=x) for x in "ABCA"]
    got = pt.check_list([a, b, c, d], infos, [], rho, NOW, 10_000, SIZING, CHECK)
    assert [v.passed for v in got] == [True, True, True, False]
    assert codes(got[3]) == ["duplicate"]
    blocked = pt.check_list([a, b, c, ticket(symbol="E", units=50)], [*infos[:3], make(symbol="E")],
                            [], rho, NOW, 10_000, SIZING, CHECK)  # fmt: skip
    assert codes(blocked[3]) == ["day_risk"]  # 380 > 300
