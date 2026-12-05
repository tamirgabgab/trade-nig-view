"""ES0's rules (ADR 0104): every rule names its sources and says whether it was verified."""

from __future__ import annotations

from dataclasses import MISSING, fields

import pytest

from app.planner import capital_gains, vehicles
from app.planner import equity_rules as eq
from app.planner.equity_rules import RULES, EquityRule

OFFICIAL = {f"capital_gains.{r.id}": r.verified for r in capital_gains.RULES} | {
    f"vehicles.{f.id}": f.verified for f in vehicles.FACTS
}


def pct(rate: float) -> str:
    return f"{rate * 100:.0f} %"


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


def test_every_rule_names_its_sources_and_none_is_verified_before_es7() -> None:
    for r in RULES:
        assert r.rule, r.id
        assert r.read, r.id
        assert r.sources, r.id
        assert all(s.name and s.url.startswith(("https://", "http://")) for s in r.sources), r.id
        assert r.verified is False, r.id


def test_what_a_rule_rests_on_is_an_official_rule_already_read() -> None:
    for r in RULES:
        assert all(OFFICIAL.get(see) is True for see in r.see), r.id


def test_the_constants_are_the_rules_numbers() -> None:
    assert pct(eq.CAPITAL_RATE) in rule("split_capital").rule
    assert pct(eq.SUBSTANTIAL_HOLDER_RATE) in rule("split_capital").rule
    assert pct(eq.TOP_RATE) in rule("brackets_2026").rule
    assert f"{eq.REFERENCE_DAYS} trading days" in rule("split_work").rule
    assert f"{eq.HOLDING_MONTHS} months" in rule("holding_period").rule
    surtax = rule("surtax").rule
    assert f"{eq.SURTAX_THRESHOLD:,.0f}" in surtax
    assert pct(eq.SURTAX_RATE) in surtax
    assert pct(eq.SURTAX_CAPITAL_RATE) in surtax
    us = rule("us_423").rule
    assert pct(eq.US_MAX_DISCOUNT) in us
    assert f"{eq.US_MAX_OFFERING_MONTHS} months" in us
    assert f"${eq.US_YEARLY_LIMIT:,.0f}" in us
    assert f"{eq.US_QUALIFYING_FROM_OFFERING_MONTHS} months" in us
    assert f"{eq.US_QUALIFYING_FROM_PURCHASE_MONTHS} after" in us
