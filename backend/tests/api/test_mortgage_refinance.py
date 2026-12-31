"""``/api/planner/mortgage/refinance`` (MG4, ADR 0303) on the synthetic E2E macro series and the
published average rates, on a day that stays."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.mortgage_refinance import (
    RefinanceHistoryRequest,
    RefinanceRequest,
    RefinanceStartOut,
    answer,
    history,
)
from app.planner.mortgage import annuity
from tests.api.test_mortgage import FIXED, PRIME, RESET, TODAY
from tests.unit.planner.test_prepay_history import MACRO

LINKED: dict[str, Any] = {"kind": "variable", "linked": True}
BASE: dict[str, Any] = {
    "start": "2022-12-20",
    "tracks": [FIXED, PRIME, RESET],
    "new": [{}, {"kind": "prime"}, LINKED],
}
#: An average of 4.00% over 12 on the day, and none that lowers the fee at the grant.
FELL: dict[str, Any] = {"average_pct": 100 * ((1 + 0.04 / 12) ** 12 - 1), "granted_pct": 10}
URL = "/api/planner/mortgage/refinance"


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("app.api.mortgage.israel_today", lambda: TODAY)
    return e2e_client


def run(client: TestClient, at: str = "", **changes: Any) -> dict[str, Any]:
    response = client.post(f"{URL}{at}", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def refused(client: TestClient, at: str = "", **changes: Any) -> tuple[str, str | None]:
    response = client.post(f"{URL}{at}", json={**BASE, **changes})
    assert response.status_code == 422, response.text
    return response.json()["detail"], response.json().get("field")


def test_the_example_by_its_numbers(client: TestClient) -> None:
    """One track of three, at 3.50%: the numbers of the plan, beside the tracks that stay."""
    got = run(client, new=[{**FELL, "rate_pct": 3.5}, None, None])
    [track] = got["tracks"]
    assert track["fee"]["total"] == pytest.approx(18_953.53, abs=0.01)
    assert track["gain"] == got["gain"] == pytest.approx(18_962.30, abs=0.01)
    assert track["pays_below_pct"] == pytest.approx(4.16042, abs=1e-5)
    assert got["back_months"] == 97
    before, after = annuity(333_000, 0.004, 240), annuity(333_000, 0.035 / 12, 240)
    assert track["payment"] == pytest.approx([before, after])
    assert got["payment"][0] - got["payment"][1] == pytest.approx(before - after)
    assert got["to_pay"][0] - got["to_pay"][1] == pytest.approx(240 * (before - after) - 18_953.53)
    assert track["ends"] == "2046-12-20"
    assert (got["owed"], got["reduction_pct"]) == (pytest.approx(1_000_000), 20)
    [wait] = got["waits"]
    assert (wait["day"], wait["reduction_pct"], wait["changes"]) == ("2027-12-20", 30, [])
    assert wait["gain"] - got["gain"] == pytest.approx(49.81, abs=0.01)
    assert 0 < wait["rise_pct"] < 0.01
    # The curve crosses 0 at the rate that pays, and the offer is on it.
    rates = [p["value"] for p in track["curve"]]
    assert rates[0] == pytest.approx(2.5)
    assert rates == sorted(rates)
    for point in track["curve"]:
        assert (point["difference"] > 0) == (point["value"] < track["pays_below_pct"])


def test_every_track_opens_at_its_average(client: TestClient) -> None:
    got = run(client)
    fixed, prime, linked = got["tracks"]
    for track in got["tracks"]:
        assert track["offer_pct"] == track["average_offer_pct"]
        assert track["average_offer_month"] == "2026-11"
    assert fixed["offer_pct"] == pytest.approx(4.77612, abs=1e-5)
    assert fixed["below"] == pytest.approx(0, abs=1e-6)  # discounted by the same average
    assert prime["fee"]["total"] == 60
    assert (prime["average"], prime["granted"]) == (None, None)
    assert linked["discount_pct"] == pytest.approx(3.50545)  # 20 years; its fee's is to the change
    assert linked["average"]["pct"] == pytest.approx(3.40728)
    # The whole is the sum of the tracks.
    assert got["gain"] == pytest.approx(sum(t["gain"] for t in got["tracks"]))
    assert got["fee"] == got["cash"] == pytest.approx(sum(t["fee"]["total"] for t in got["tracks"]))
    # On 20 December 2027 the grant is five years old and the linked rate changes.
    [wait] = got["waits"]
    assert (wait["reduction_pct"], wait["changes"]) == (30, [2])


def test_costs_are_split_by_what_is_left(client: TestClient) -> None:
    plain, got = run(client), run(client, costs=3_000)
    assert [t["costs"] for t in got["tracks"]] == pytest.approx([999, 999, 1002])
    assert got["gain"] == pytest.approx(plain["gain"] - 3_000)
    assert got["cash"] == pytest.approx(plain["cash"] + 3_000)
    alone = run(client, costs=3_000, new=[{**FELL}, None, None])
    assert alone["tracks"][0]["costs"] == 3_000
    assert alone["tracks"][0]["pays_below_pct"] < 4.1  # the rate that pays counts them


def test_the_fee_in_the_loan(client: TestClient) -> None:
    offer = {**FELL, "rate_pct": 3.5}
    got = run(client, new=[offer, None, None], fee_in_loan=True, costs=500)
    [track] = got["tracks"]
    assert got["cash"] == 500
    assert track["payment"][1] == pytest.approx(
        annuity(333_000 + track["fee"]["total"], 0.035 / 12, 240)
    )
    assert track["pays_below_pct"] < 4.1604


def test_another_term_and_another_kind(client: TestClient) -> None:
    got = run(client, new=[{**FELL, "rate_pct": 3.5, "months": 480}, None, None])
    [track] = got["tracks"]
    assert track["ends"] == "2066-12-20"
    assert track["payment"][1] == pytest.approx(annuity(333_000, 0.035 / 12, 480))
    assert track["gain"] > 21_832  # longer than the 25 years of the plan's example
    [wait] = got["waits"]
    assert wait["gain"] > 0
    moved = run(client, new=[{**FELL, "kind": "prime"}, None, None])
    assert [w for w in moved["warnings"] if "changes its kind" in w]
    assert not [w for w in got["warnings"] if "changes its kind" in w]


def test_typed_averages_are_of_their_own_track(client: TestClient) -> None:
    got = run(
        client, new=[{**FELL}, {"kind": "prime"}, {**LINKED, "average_pct": 2, "granted_pct": 9}]
    )
    fixed, _, linked = got["tracks"]
    assert (fixed["average"]["month"], linked["average"]) == (None, {"pct": 2, "month": None})
    assert fixed["fee"]["total"] == pytest.approx(18_953.53, abs=0.01)
    assert linked["fee"]["discounting"] > 0
    # The fee's typed average is to the change of the rate: the gain keeps the published one.
    assert linked["discount_pct"] == pytest.approx(3.50545)


def test_a_rate_that_will_change_is_told(client: TestClient) -> None:
    """The Bank of Israel rate typed is a point above the one the variable rate was set by."""
    told = run(client, rate_pct=1.25)["warnings"]
    [note] = [w for w in told if w.startswith("Track 3, if it stays")]
    assert "4.20% and not 3.20% from 2027-12-20" in note
    assert "A linked rate follows the real yield of bonds" in note
    assert not [w for w in run(client)["warnings"] if "if it stays" in w]


def test_what_a_wait_is_for(client: TestClient) -> None:
    # Two years old: both reductions are ahead, and the change of the variable one between them.
    young = run(client, start="2024-12-20", new=[{}, None, {**LINKED}])
    assert [(w["day"], w["reduction_pct"], w["changes"]) for w in young["waits"]] == [
        ("2027-12-20", 20, []),
        ("2029-12-20", 30, [2]),
    ]
    # Prime has no discounting to wait for.
    assert run(client, new=[None, {"kind": "prime"}, None])["waits"] == []
    # After five years only a change of a rate is.
    old = run(client, start="2019-12-20", new=[{}, None, {**LINKED}])
    assert [(w["day"], w["changes"]) for w in old["waits"]] == [("2029-12-20", [2])]


def test_the_last_payment_changes_no_rate(client: TestClient) -> None:
    """A variable rate of ten years, set every five: the end of the tenth is no change of it."""
    ending = {**RESET, "months": 120}
    got = run(client, start="2020-12-20", tracks=[FIXED, ending], new=[{}, {**LINKED}])
    assert got["waits"] == []


def test_a_rate_that_changes_today_is_told(client: TestClient) -> None:
    """The first row of the later days is today's: the change that takes the discounting off."""
    of: dict[str, Any] = {"start": "2021-12-20", "new": [{}, None, {**LINKED}]}
    assert run(client, **of)["changes"] == [2]
    # A day after the payment the fee is already of the new period.
    assert run(client, day="2026-12-21", **of)["changes"] == []


def test_a_wait_after_the_rate_was_set_again_today(client: TestClient) -> None:
    """Three years old, a rate set every three: on a later day of the same period the average of
    its grant is today's, so nothing is discounted however far above it the loan is."""
    track = {**FIXED, "kind": "variable", "reset_years": 3, "rate_pct": 7}
    old: dict[str, Any] = {"start": "2023-12-20", "tracks": [track], "new": [{"kind": "variable"}]}
    got = run(client, **old)
    assert got["fee"] == 60
    assert [(w["day"], w["fee"]) for w in got["waits"]] == [
        ("2028-12-20", 60),
        ("2029-12-20", 60),
    ]


@pytest.mark.parametrize(
    ("track", "new"),
    [
        ({**FIXED, "months": 300, "rate_pct": 5.6}, {"rate_pct": 4.5}),
        ({**FIXED, "months": 300, "rate_pct": 5.6}, {}),  # an offer at the average of that time
        ({**FIXED, "months": 300, "linked": True}, {"linked": True, "rate_pct": 3}),
        ({**RESET, "months": 300, "reset_years": 7}, {**LINKED, "rate_pct": 3}),
    ],
)
def test_a_wait_is_the_answer_of_its_own_day(
    client: TestClient, track: dict[str, Any], new: dict[str, Any]
) -> None:
    """The averages are of the time left then: 260 months today are "up to 25 years", and the 240
    that are left on the five years' day "up to 20"."""
    of: dict[str, Any] = {
        "start": "2023-08-20",
        "amounts": "borrowed",
        "tracks": [track],
        "new": [new],
    }
    got = run(client, **of)
    [wait] = [w for w in got["waits"] if w["day"] == "2028-08-20"]
    then = run(client, day=wait["day"], **of)
    # Prices rise by the day until the day asked for, and by the month after it: agorot of a
    # linked track.
    assert wait["fee"] == pytest.approx(then["fee"], rel=1e-4)
    # Today the gain is worth less, by the average rate for the time left today.
    prices = 1.02 ** (20 / 12) if track.get("linked") else 1.0
    worth = (1 + got["tracks"][0]["discount_pct"] / 100) ** (-20 / 12) / prices
    assert wait["gain"] == pytest.approx(worth * then["gain"], rel=1e-4)


def test_the_offers_may_rise_from_the_ones_on_the_screen(client: TestClient) -> None:
    """An offer at the average is by the time left on the later day; the same one typed stays."""
    loan: dict[str, Any] = {
        "start": "2023-08-20",
        "tracks": [{**FIXED, "months": 300, "rate_pct": 5.6}],
    }
    average = run(client, new=[{}], **loan)
    typed = run(client, new=[{"rate_pct": average["tracks"][0]["offer_pct"]}], **loan)
    for a, t in zip(average["waits"], typed["waits"], strict=True):
        assert a["gain"] > t["gain"] + 1_000
        assert a["rise_pct"] == pytest.approx(t["rise_pct"])


def test_the_costs_of_a_wait_are_all_of_them(client: TestClient) -> None:
    """A track that ends before the later day leaves its part of them to the others."""
    short = {**FIXED, "amount": 100_000, "months": 58}
    tracks: dict[str, Any] = {"tracks": [short, FIXED], "new": [FELL, FELL]}
    only: dict[str, Any] = {"tracks": [FIXED], "new": [FELL]}

    def lost(of: dict[str, Any]) -> float:
        free, paid = (run(client, costs=costs, **of)["waits"][0]["gain"] for costs in (0, 4_000))
        return free - paid

    assert lost(tracks) == pytest.approx(lost(only))


def test_refusals(client: TestClient) -> None:
    assert refused(client, new=[None, None, None]) == (
        "Mark a track to refinance",
        "mortgage_new",
    )
    assert refused(client, new=[{}])[1] == "mortgage_new"
    assert refused(client, day="2020-01-01")[1] == "mortgage_day"


def test_history_from_every_month(client: TestClient) -> None:
    got = run(client, "/history", track=0)
    assert [s["years"] for s in got["sweeps"]] == list(range(1, 11))
    assert got["years"] == 4
    assert got["offer_margin_pct"] == 0
    assert got["loan_margin_pct"] == pytest.approx(4.8 - 4.7933, abs=1e-4)
    first = got["sweeps"][0]
    assert first["starts"][0]["taken"] == "2013-04-20"
    assert first["separate"] == pytest.approx((len(first["starts"]) - 1 + 12) / 12)
    # An offer half a point below the average gains more on every start.
    better = run(client, "/history", track=0, new=[{"rate_pct": 4.27612}, None, None])
    assert better["offer_margin_pct"] == pytest.approx(-0.5, abs=1e-4)
    for before, after in zip(got["sweeps"], better["sweeps"], strict=True):
        for a, b in zip(before["starts"], after["starts"], strict=True):
            assert b["gain"] > a["gain"]


def test_history_that_cannot_run(client: TestClient) -> None:
    text, field = refused(client, "/history", track=1)
    assert "no discounting" in text
    assert field == "mortgage_new"
    assert refused(client, "/history", track=0, new=[None, {"kind": "prime"}, None]) == (
        "Mark the track to look at in history",
        "mortgage_new",
    )


def test_a_loan_from_before_the_averages(client: TestClient) -> None:
    long = {**FIXED, "months": 360}
    old: dict[str, Any] = {"start": "2008-12-20", "tracks": [long], "new": [{}]}
    assert [w for w in run(client, **old)["warnings"] if w.startswith("Track 1: The average")]
    got = run(client, "/history", **old)
    assert got["loan_margin_pct"] == 0
    assert [w for w in got["warnings"] if "not published" in w]
    typed = run(client, "/history", **{**old, "new": [{"granted_pct": 5}]})
    assert typed["loan_margin_pct"] == pytest.approx(4.8 - 100 * 12 * (1.05 ** (1 / 12) - 1))


#: Taken in December 2023, at a Bank of Israel rate of 4.75%: it has moved since.
MOVED: dict[str, Any] = {"start": "2023-12-20", "day": str(TODAY)}


def own_start(monkeypatch: pytest.MonkeyPatch, **of: Any) -> RefinanceStartOut:
    """The sweep's start of the loan's own day, on the published Bank of Israel rate."""
    monkeypatch.setattr("app.api.mortgage.israel_today", lambda: TODAY)
    got = history(RefinanceHistoryRequest.model_validate({**MOVED, **of}), MACRO)
    [sweep] = [s for s in got.sweeps if s.years == 3]
    return next(s for s in sweep.starts if s.day == TODAY)


@pytest.mark.parametrize(
    ("kind", "new", "of"),
    [
        ({}, {}, {}),
        ({"kind": "variable"}, {"kind": "variable"}, {}),
        # A linked rate is real: the answer of a Bank of Israel rate that is back where it was.
        (LINKED, {"linked": True}, {"rate_pct": 4.75}),
    ],
)
def test_the_start_of_the_loans_own_day_is_todays_answer(
    monkeypatch: pytest.MonkeyPatch, kind: dict[str, Any], new: dict[str, Any], of: dict[str, Any]
) -> None:
    loan: dict[str, Any] = {"tracks": [{**FIXED, "rate_pct": 5, **kind}], "new": [new]}
    start = own_start(monkeypatch, **loan)
    today = answer(RefinanceRequest.model_validate({**MOVED, **loan, **of}), MACRO)
    [track] = today.tracks
    assert (start.rate_pct, start.offer_pct) == pytest.approx((track.rate_pct, track.offer_pct))
    assert (start.fee, start.gain) == pytest.approx((today.fee, today.gain))


def test_an_average_typed_for_the_fee_leaves_the_loans_rate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It is of the time left, and the loan's margin is above the average of its whole term."""
    loan: dict[str, Any] = {"tracks": [FIXED], "new": [{"granted_pct": 5.2}]}
    assert own_start(monkeypatch, **loan).rate_pct == pytest.approx(FIXED["rate_pct"])
