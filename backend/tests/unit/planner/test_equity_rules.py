"""ES0's rules (ADR 0104): every rule names its sources and says whether it was verified."""

from __future__ import annotations

from dataclasses import MISSING, fields

import pytest

from app.planner import capital_gains, vehicles
from app.planner import equity_rules as eq
from app.planner.equity_rules import RULES, EquityRule

#: The hosts an official document is read on (ES7).
OFFICIAL_HOSTS = ("https://www.gov.il/", "https://www.btl.gov.il/", "https://uscode.house.gov/")
OFFICIAL = {f"capital_gains.{r.id}": r.verified for r in capital_gains.RULES} | {
    f"vehicles.{f.id}": f.verified for f in vehicles.FACTS
}


def pct(rate: float) -> str:
    return f"{rate * 100:.0f}%"


def rule(rule_id: str) -> EquityRule:
    return next(r for r in RULES if r.id == rule_id)


def test_the_rules_are_the_fifteen_of_es0() -> None:
    ids = [r.id for r in RULES]
    assert len(ids) == len(set(ids))
    assert set(ids) == {
        "split_work",
        "split_capital",
        "surtax",
        "rsu_work",
        "espp_work",
        "holding_period",
        "early_sale",
        "tax_event",
        "capital_loss",
        "ni_health",
        "track_3i",
        "foreign_share",
        "brackets_2026",
        "credit_point",
        "us_423",
    }


def test_a_rule_cannot_be_made_without_saying_whether_it_was_verified() -> None:
    verified = next(f for f in fields(EquityRule) if f.name == "verified")
    assert verified.default is MISSING
    with pytest.raises(TypeError):
        EquityRule("x", "text", (eq.Source("s", "https://a"),))  # type: ignore[call-arg]


def test_every_rule_names_its_official_sources() -> None:
    for r in RULES:
        assert r.rule, r.id
        assert r.read, r.id
        assert r.sources, r.id
        assert all(s.name and s.url.startswith(OFFICIAL_HOSTS) for s in r.sources), r.id
        assert r.verified, r.id


def test_what_a_rule_rests_on_is_an_official_rule_already_read() -> None:
    for r in RULES:
        assert all(OFFICIAL.get(see) is True for see in r.see), r.id


def test_the_constants_are_the_rules_numbers_and_the_official_ones() -> None:
    # Whole phrases, so that "5%" never matches inside "25%".
    assert f"capital gain at {pct(eq.CAPITAL_RATE)}" in rule("split_capital").rule
    assert f"{pct(eq.TOP_RATE)} to 60,130, then the surtax" in rule("brackets_2026").rule
    assert f"the {eq.REFERENCE_DAYS} trading days before" in rule("split_work").rule
    assert f"holds the shares {eq.HOLDING_MONTHS} months" in rule("holding_period").rule
    threshold = f"{eq.SURTAX_THRESHOLD:,.0f}"
    surtax = rule("surtax").rule
    assert f"{pct(eq.SURTAX_RATE)} above {threshold} a year on both parts" in surtax
    assert f"{pct(eq.SURTAX_CAPITAL_RATE)} more on the capital part" in surtax
    # What rests on an official rule keeps its numbers.
    official = {r.id: r.rule for r in capital_gains.RULES}
    assert f"up to {pct(eq.CAPITAL_RATE)}" in official["rate"]
    assert f"{pct(eq.SURTAX_RATE)} on taxable income above {threshold}" in official["surtax"]
    assert f"{pct(eq.SURTAX_CAPITAL_RATE)} more on capital income" in official["surtax"]
