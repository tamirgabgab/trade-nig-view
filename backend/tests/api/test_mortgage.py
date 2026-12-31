"""``/api/planner/mortgage`` (MG2, ADR 0301): against a scalar model written apart from the engine,
on the synthetic E2E macro series and a day that stays."""

from __future__ import annotations

import math
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

TODAY = date(2026, 12, 20)
FIXED: dict[str, Any] = {"amount": 333_000, "months": 288, "rate_pct": 4.8}
PRIME: dict[str, Any] = {"amount": 333_000, "months": 288, "kind": "prime", "rate_pct": -0.5}
RESET: dict[str, Any] = {
    "amount": 334_000,
    "months": 288,
    "kind": "variable",
    "rate_pct": 3.2,
    "linked": True,
}
BASE: dict[str, Any] = {
    "start": "2022-12-20",
    "tracks": [FIXED, PRIME, RESET],
    "amount": 100_000,
}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("app.api.mortgage.israel_today", lambda: TODAY)
    return e2e_client


def run(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/mortgage", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def refused(client: TestClient, **changes: Any) -> tuple[str, str | None]:
    response = client.post("/api/planner/mortgage", json={**BASE, **changes})
    assert response.status_code == 422, response.text
    return response.json()["detail"], response.json().get("field")


def test_three_ways_against_a_scalar_model(client: TestClient) -> None:
    """₪333,000 left at 4.8% for 240 months, ₪100,000 repaid with no fee (the rates rose), prices
    2% a year, 25% on the real gain: every number month by month."""
    got = run(client, tracks=[FIXED])
    r, prices = 0.048 / 12, 1.02 ** (1 / 12)
    payment = 333_000 * r / (1 - (1 + r) ** -240)
    after = {"shorter": payment, "lower": payment * 233 / 333}

    def saved(way: str) -> list[float]:
        left, out = 233_000.0, list[float]()
        for _ in range(240):
            paid = min(after[way], left * (1 + r))
            left = left * (1 + r) - paid
            out.append(payment - paid)
        return out

    def account(deposits: list[float], yearly: float) -> float:
        monthly = (1 + yearly) ** (1 / 12)
        value = gain = 0.0
        for k, paid in enumerate(deposits):
            worth = paid * monthly ** (240 - k)
            value += worth
            gain += max(worth - paid * prices ** (240 - k), 0.0)
        return value - 0.25 * gain

    keep = got["keep"]
    assert (got["left"], got["owed"]) == pytest.approx((333_000, 333_000))
    assert (keep["payment"], keep["to_pay"]) == pytest.approx((payment, 240 * payment))
    assert (keep["payments"], keep["ends"]) == (240, "2046-12-20")
    invested = account([100_000.0], 0.06)
    assert keep["money"] == pytest.approx(invested, rel=1e-9)
    assert keep["money_real"] == pytest.approx(invested / 1.02**20, rel=1e-9)
    for option in got["options"]:
        way = option["after"]
        cut = saved(way)
        left = [k for k, s in enumerate(cut) if payment - s > 0.005]
        assert option["fee"]["total"] == 0
        assert option["payment"] == pytest.approx(after[way])
        assert option["payments"] == left[-1] + 1
        assert option["to_pay"] == pytest.approx(100_000 + 240 * payment - sum(cut))
        money = account([0.0, *cut], 0.06)
        assert option["money"] == pytest.approx(money, rel=1e-9)
        assert option["ahead"] == pytest.approx(invested - money, rel=1e-7)
        bar = option["bar"]["nominal_pct"] / 100
        assert account([100_000.0], bar) == pytest.approx(account([0.0, *cut], bar), rel=1e-9)
        assert option["bar"]["real_pct"] == pytest.approx(100 * ((1 + bar) / 1.02 - 1))
        assert option["bar"]["untaxed_pct"] == pytest.approx(100 * ((1 + r) ** 12 - 1))
        for point in option["curve"][:: len(option["curve"]) // 4]:
            at = point["value"] / 100
            want = account([100_000.0], at) - account([0.0, *cut], at)
            assert point["difference"] == pytest.approx(want, rel=1e-7, abs=1e-3)
    assert [o["payments"] for o in got["options"]] == [142, 240]


@pytest.mark.parametrize("track", [0, 1, 2])
def test_the_curve_is_equal_at_the_bar_and_the_loan_adds_up(client: TestClient, track: int) -> None:
    got = run(client, track=track)
    assert got["owed"] == pytest.approx(1_000_000)
    assert got["left"] == pytest.approx(BASE["tracks"][track]["amount"])
    alone = [run(client, tracks=[t])["keep"]["payment"] for t in BASE["tracks"]]
    assert got["keep"]["payment"] == pytest.approx(sum(alone))
    for option in got["options"]:
        bar, curve = option["bar"]["nominal_pct"], option["curve"]
        below = [p["difference"] for p in curve if p["value"] < bar]
        above = [p["difference"] for p in curve if p["value"] > bar]
        assert max(below) < 0 < min(above)
        at_bar = run(client, track=track, return_pct=bar)
        here = next(o for o in at_bar["options"] if o["after"] == option["after"])
        assert here["ahead"] == pytest.approx(0, abs=1e-3)


def test_what_is_left_today_is_what_was_borrowed_then(client: TestClient) -> None:
    """The same loan by either amount, also for a repayment two years from now."""
    for day in (None, "2028-12-25"):
        borrowed = run(client, amounts="borrowed", track=2, day=day)
        today = [run(client, amounts="borrowed", track=i, amount=None)["left"] for i in range(3)]
        tracks = [{**t, "amount": left} for t, left in zip(BASE["tracks"], today, strict=True)]
        left = run(client, tracks=tracks, track=2, day=day)
        assert left["owed"] == pytest.approx(borrowed["owed"])
        for a, b in zip(left["options"], borrowed["options"], strict=True):
            assert a["to_pay"] == pytest.approx(b["to_pay"])
            assert a["bar"]["nominal_pct"] == pytest.approx(b["bar"]["nominal_pct"])


def test_all_of_a_track(client: TestClient) -> None:
    got = run(client, amount=None)
    assert got["amount"] == got["left"] == pytest.approx(333_000)
    shorter, lower = got["options"]
    assert (shorter["payments"], shorter["ends"]) == (0, "2026-12-20")
    assert shorter["bar"] == lower["bar"]
    rest = run(client, tracks=[PRIME, RESET], amount=1)["keep"]["payment"]
    assert shorter["payment"] == lower["payment"] == pytest.approx(rest)


def test_the_averages_of_the_fee(client: TestClient) -> None:
    fixed = run(client)
    assert (fixed["discounted"], fixed["average"]["month"]) == (240, "2026-11")
    assert (fixed["average"]["pct"], fixed["granted"]["pct"]) == pytest.approx((4.88207, 4.81))
    prime = run(client, track=1)
    assert (prime["discounted"], prime["average"], prime["granted"]) == (0, None, None)
    assert [o["fee"]["total"] for o in prime["options"]] == [60, 60]
    # A variable rate: the twelve months to its change, and the linked table.
    reset = run(client, track=2)
    assert (reset["discounted"], reset["average"]["pct"]) == (12, pytest.approx(3.40728))
    assert any("changes on 2027-12-20" in w for w in reset["warnings"])
    # On the very day of the change ₪60 alone; five days later all of the next five years.
    change = run(client, track=2, day="2027-12-20", average_pct=1)
    assert (change["discounted"], change["options"][1]["fee"]["total"]) == (0, 60)
    late = run(client, track=2, day="2027-12-25", average_pct=1)
    assert late["discounted"] == 60
    assert late["options"][1]["fee"]["discounting"] > 1000


def test_a_typed_average_makes_a_fee_with_two_ways(client: TestClient) -> None:
    got = run(client, average_pct=3, granted_pct=5, notice=False)
    assert got["average"] == {"pct": 3, "month": None}
    shorter, lower = got["options"]
    assert (shorter["fee"]["no_notice"], shorter["fee"]["operational"]) == (100, 60)
    assert shorter["fee"]["total"] > shorter["fee"]["other"] > 0
    # The other way is the share of the whole loan's fee, which lower payments pay anyway.
    assert shorter["fee"]["other"] == pytest.approx(lower["fee"]["total"])
    assert lower["fee"]["other"] is None
    fee = shorter["fee"]
    parts = fee["operational"] + fee["no_notice"] + fee["index"] + fee["discounting"]
    assert fee["total"] == pytest.approx(parts - fee["reduction"])
    assert fee["reduction"] == pytest.approx(0.2 * fee["discounting"])  # four years
    share = run(client, average_pct=3, granted_pct=5, notice=False, fee_way="share")["options"][0]
    assert share["fee"]["total"] == pytest.approx(shorter["fee"]["other"])
    # The dearer way's money goes in: the account is above the cheaper way's by the difference.
    assert got["keep"]["money"] > run(client, average_pct=6)["keep"]["money"]
    assert share["bar"]["nominal_pct"] > shorter["bar"]["nominal_pct"]
    # With all of it repaid there is no part to choose a way for.
    whole = run(client, average_pct=3, granted_pct=5, amount=None)["options"]
    assert [o["fee"]["other"] for o in whole] == [None, None]


def test_a_loan_from_before_the_averages_says_so(client: TestClient) -> None:
    old = {"start": "2012-01-20", "tracks": [{**FIXED, "months": 360}]}
    got = run(client, **old)
    assert got["granted"] is None
    assert any("March 2013" in w for w in got["warnings"])
    assert not any("March 2013" in w for w in run(client, **old, granted_pct=5)["warnings"])


def test_the_assumed_rate_and_the_settings_tax(client: TestClient) -> None:
    same, higher = run(client, track=1), run(client, track=1, rate_pct=8)
    assert same["owed"] == higher["owed"]
    assert higher["options"][0]["bar"]["nominal_pct"] > same["options"][0]["bar"]["nominal_pct"]
    doc = client.get("/api/settings").json()
    doc["settings"]["planner"]["gains_tax_pct"] = 0
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
    bar = run(client)["options"][0]["bar"]
    assert bar["nominal_pct"] == pytest.approx(bar["untaxed_pct"])


def test_drawn_worlds_give_a_range_that_repeats(client: TestClient) -> None:
    got = run(client, track=1, draw=True, runs=40)
    again = run(client, track=1, draw=True, runs=40)
    assert got["worlds"] == 40
    ranges = [o["drawn"] for o in got["options"]]
    assert ranges == [o["drawn"] for o in again["options"]]
    assert all(low < middle < high for low, middle, high in ranges)
    other = run(client, track=1, draw=True, runs=40, seed=7)
    assert other["options"][0]["drawn"] != got["options"][0]["drawn"]
    # A fixed unlinked rate: only the inflation of the real gain's tax moves it.
    fixed, prime = (o["options"][0]["drawn"] for o in (run(client, draw=True, runs=40), got))
    assert fixed[2] - fixed[0] < (prime[2] - prime[0]) / 2
    assert run(client)["worlds"] is None


def test_all_that_is_left_is_repaid_by_its_amount_too(client: TestClient) -> None:
    """What is left today is typed, and the table that is scaled to it may miss it by a rounding."""
    for amount in (100_000, 333_333.33, 991_099, 512_345.67):
        for track in (FIXED, PRIME, RESET):
            got = run(client, tracks=[{**track, "amount": amount}], amount=amount)
            assert got["amount"] == pytest.approx(amount, abs=0.005)
            assert [o["payments"] for o in got["options"]] == [0, 0]


def test_all_of_a_linked_track_is_repaid_in_every_drawn_world(client: TestClient) -> None:
    """A world starts from the known index as it is, so what is left on the day is the same."""
    linked = [RESET, {**FIXED, "linked": True}]
    for track in linked:
        for amount in (333_000, 333_333.33, 333_500, 333_777.77):
            for repaid in (None, amount):
                tracks = [{**track, "amount": amount}]
                got = run(client, tracks=tracks, amount=repaid, draw=True, runs=10)
                assert got["worlds"] == 10


def test_one_payment_left_and_a_fee_that_is_most_of_the_money(client: TestClient) -> None:
    """The bar is far below nothing, or there is none: every number is still a number."""
    last = {"tracks": [{"amount": 10_000, "months": 49, "rate_pct": 4.8}]}
    got = run(client, **last, amount=120)
    curve = got["options"][0]["curve"]
    assert got["options"][0]["bar"]["nominal_pct"] < -99
    assert curve[0]["value"] == -100
    assert all(math.isfinite(p["difference"]) for p in curve)
    none = run(client, **last, amount=50, draw=True, runs=20)
    assert [o["drawn"] for o in none["options"]] == [None, None]
    assert any(w.startswith("In 20 of the 20 drawn worlds") for w in none["warnings"])


@pytest.mark.parametrize(
    ("changes", "field", "says"),
    [
        ({"day": "2026-12-19"}, "mortgage_day", "passed"),
        ({"start": "2027-01-01"}, "mortgage_start", "after the repayment"),
        ({"start": "1990-01-01", "tracks": [{**FIXED, "months": 480}]}, "mortgage_start", "1994"),
        ({"track": 2, "tracks": [FIXED]}, "mortgage_track", "no track 3"),
        ({"amount": 333_001}, "mortgage_amount", "₪333,000.00 left"),
        (
            {"tracks": [FIXED, {**PRIME, "months": 48}]},
            "mortgage_tracks",
            "Track 2 ends on 2026-12-20, by the repayment: remove it",
        ),
        (
            {"tracks": [{**FIXED, "repayment": "grace", "grace_months": 288}]},
            "mortgage_tracks",
            "grace period",
        ),
    ],
)
def test_a_refusal_names_its_field(
    client: TestClient, changes: dict[str, Any], field: str, says: str
) -> None:
    detail, at = refused(client, **changes)
    assert says in detail
    assert at == field


def test_the_same_money_to_each_track(client: TestClient) -> None:
    """A row of ``tracks`` is that track picked, its averages the published ones, and its bars the
    ones of the rate typed."""
    small = {**PRIME, "amount": 60_000}
    loan = {"tracks": [FIXED, small, RESET], "track": 2, "rate_pct": 3.0}
    got = run(client, **loan, average_pct=1.5, granted_pct=1.0)
    assert got["rates_pct"] == pytest.approx([2, 3, 4])
    assert [t["amount"] for t in got["tracks"]] == pytest.approx([100_000, 60_000, 100_000])
    for i, row in enumerate(got["tracks"]):
        typed = {"average_pct": 1.5, "granted_pct": 1.0} if i == 2 else {}
        for k, rate in enumerate(got["rates_pct"]):
            one = run(
                client, **{**loan, "track": i, "amount": row["amount"], "rate_pct": rate, **typed}
            )
            for way, option in zip(row["ways"], one["options"], strict=True):
                assert way["after"] == option["after"]
                assert way["fee"] == pytest.approx(option["fee"]["total"], rel=1e-9)
                assert way["bars"][k] == pytest.approx(option["bar"]["nominal_pct"], rel=1e-9)
    # A fixed rate does not hear of it; prime does, a point for a point, and the tax adds to it.
    fixed, prime, _ = (t["ways"][1]["bars"] for t in got["tracks"])
    assert fixed[0] == fixed[1] == fixed[2]
    assert 2 < prime[2] - prime[0] < 2 / 0.75
