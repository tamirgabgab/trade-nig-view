"""The changes to a drawn expression (LK13), each as the user makes it: what the texts are after
it, what stays as a loose part, what cannot be done and why."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import TypeAdapter

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import compile_expression
from app.analysis.schematic import draft
from app.analysis.schematic_edit import Edit, Edited, SchematicEditError, edited
from app.models.bars import Interval

EDIT: TypeAdapter[Any] = TypeAdapter(Edit)
SAVED = {"dip": "rsi($n) < 30 and close > open", "n": "14"}


def find(texts: list[str], text: str) -> int:
    """The block of ``texts`` that is written ``text``."""
    return next(i for i, b in enumerate(draft(texts, SAVED.get).blocks) if b.text == text)


def do(texts: list[str], what: str, at: str, **more: Any) -> Edited:
    if isinstance(more.get("source"), str):
        more["source"] = find(texts, more["source"])
    edit = EDIT.validate_python({"do": what, "block": find(texts, at), **more})
    got = edited(texts, edit, SAVED.get)
    assert edited(got.texts, EDIT.validate_python({"do": "wire", "block": len(draft(
        got.texts, SAVED.get).blocks) - 1, "pin": 0, "text": got.texts[0]}), SAVED.get)  # fmt: skip
    return got


def shown(got: Edited) -> str | None:
    return None if got.block is None else draft(got.texts, SAVED.get).blocks[got.block].text


def test_a_rule_built_from_nothing() -> None:
    got = do(["_truth"], "wire", "Result", pin=0, text="_truth and _truth")
    assert got == (["_truth1 and _truth2"], False, 0)
    got = do(got.texts, "wire", "_ and _", pin=0, text="_number < _number")
    assert got.texts == ["_number1 < _number2 and _truth3"]
    assert shown(got) == "_ < _"
    got = do(got.texts, "wire", "_ < _", pin=0, text="rsi(14)")
    got = do(got.texts, "wire", "rsi(14) < _", pin=1, text="30")
    assert shown(got) == "rsi(14) < 30"  # a number has no block of its own
    got = do(got.texts, "wire", "rsi(14) < 30 and _", pin=1, text="$dip")
    assert got.texts == ["rsi(14) < 30 and $dip"]
    assert got.whole


def test_a_block_taken_out_leaves_an_empty_pin_and_its_inputs_loose() -> None:
    got = do(["held(rsi(14) < 30, 5) and close > open"], "remove", "held(rsi(14) < 30, 5)")
    assert (got.texts, got.whole) == (["_truth1 and close > open", "rsi(14) < 30"], False)
    assert shown(got) == "_ and close > open"  # its empty input is the next thing to fill
    got = do(got.texts, "wire", "_ and close > open", pin=0, source="rsi(14) < 30")
    assert got.texts == ["rsi(14) < 30 and close > open"]
    assert shown(got) == "rsi(14) < 30 and close > open"
    # A loose part is taken out whole, block by block.
    got = do(["close > open", "abs(close)"], "remove", "abs(close)")
    assert (got.texts, got.block) == (["close > open", "close"], None)
    assert do(got.texts, "remove", "close").texts != ["close > open"]


def test_a_block_read_twice_is_changed_in_both_places() -> None:
    both = ["rsi(14) > 30 and rsi(14) < 70"]
    assert do(both, "give", "rsi(14)", pin=0, text="7").texts == ["rsi(7) > 30 and rsi(7) < 70"]
    got = do(both, "remove", "rsi(14)")
    assert got.texts == ["_number1 > 30 and _number2 < 70"]
    # One block with an empty pin, read twice, stays one.
    twice = do(["change(mean(close, 5), 1) > mean(close, 5)"], "remove", "close")
    assert twice.texts == ["change(mean(_number1, 5), 1) > mean(_number1, 5)"]
    assert do(twice.texts, "wire", "mean(_, 5)", pin=0, text="high").texts == [
        "change(mean(high, 5), 1) > mean(high, 5)"
    ]


def test_a_block_put_on_a_wire_takes_what_came_there() -> None:
    rule = ["rsi(14) < 30 and close > open"]
    got = do(rule, "wire", "rsi(14) < 30 and close > open", pin=0, text="not _truth", between=True)
    assert got.texts == ["not rsi(14) < 30 and close > open"]
    assert shown(got) == "not rsi(14) < 30"
    # Only an input of its kind.
    got = do(rule, "wire", "rsi(14) < 30", pin=0, between=True,
             text="value_when(_truth, _number)")  # fmt: skip
    assert got.texts == ["value_when(_truth1, rsi(14)) < 30 and close > open"]
    with pytest.raises(SchematicEditError, match="no input for a number"):
        do(rule, "wire", "rsi(14) < 30", pin=0, text="count(_truth, 5)", between=True)
    # What does not take it leaves it loose, and so does an empty wire.
    got = do(rule, "wire", "rsi(14) < 30", pin=0, text="count(_truth, 5)")
    assert got.texts == ["count(_truth1, 5) < 30 and close > open", "rsi(14)"]
    assert do(rule, "wire", "rsi(14) < 30", pin=0).texts == [
        "_number1 < 30 and close > open",
        "rsi(14)",
    ]


def test_a_gate_takes_more_and_fewer_inputs() -> None:
    gate = "rsi(14) < 30 and close > open"
    got = do([gate], "grow", gate)
    assert got.texts == [f"{gate} and _truth1"]
    assert do(got.texts, "spare", f"{gate} and _", pin=2).texts == [gate]
    # The other input is what a gate of one would be.
    got = do([gate], "spare", gate, pin=1)
    assert got.texts == ["rsi(14) < 30", "close > open"]
    assert got.whole
    assert shown(got) == "rsi(14) < 30"
    score = "score(close > open, 1, rsi(14) < 30, 2, high > low, 1)"
    got = do([f"{score} >= 2"], "spare", score, pin=2)
    assert got.texts == ["score(close > open, 1, high > low, 1) >= 2", "rsi(14) < 30"]
    got = do(got.texts, "grow", "score(close > open, 1, high > low, 1)")
    assert got.texts[0] == "score(close > open, 1, high > low, 1, _truth1, 1) >= 2"
    with pytest.raises(SchematicEditError, match="needs this input"):
        do(["close > open"], "spare", "close > open", pin=0)
    with pytest.raises(SchematicEditError, match="takes no more inputs"):
        do(["close > open"], "grow", "close > open")


def test_a_parameter_that_a_change_moved_is_found_by_its_name() -> None:
    """A fast length that was typed on the drawing from before the signal length got its own."""
    block = "macd(signal_length=5).macd"
    first = do(["macd().macd > 0"], "give", "macd().macd", pin=2, role="Signal smoothing", text="5")
    assert first.texts == [f"{block} > 0"]
    got = do(first.texts, "give", block, pin=0, role="Fast length", text="8")
    assert got.texts == ["macd(signal_length=5, fast_length=8).macd > 0"]
    # With no name the place is all; of two with one name (a score's weights), it says which.
    got = do(first.texts, "give", block, pin=0, text="8")
    assert got.texts == ["macd(signal_length=8).macd > 0"]
    score = "score(close > open, 1, high > low, 1)"
    got = do([f"{score} >= 2"], "give", score, pin=3, role="weight", text="2")
    assert got.texts == ["score(close > open, 1, high > low, 2) >= 2"]


def test_the_parameters() -> None:
    latch = "latch(close > open, high > low)"
    got = do([latch], "give", latch, pin=3, text='"set"')
    assert got.texts == ['latch(close > open, high > low, 100, "set")']
    then = "close > open then high > low within 5"
    got = do([then], "give", then, pin=3, text="2")
    assert got.texts == ["close > open then high > low within 2 to 5"]
    got = do([then], "give", then, pin=4)
    assert got.texts == [f"{then} while _truth1"]
    text = f"{then} while _"
    assert do(got.texts, "spare", text, pin=3).texts == [then]
    assert do(["rsi(14) < 30"], "give", "rsi(14)", pin=0, text="$n").texts == ["rsi($n) < 30"]
    macd = "macd(12, 26, 9)"
    assert do([f"{macd} > 0"], "change", macd, op="macd.hist").texts == [f"{macd}.hist > 0"]
    for bad in ("14) or (true", "$n) or (true", "close > open", "14, 2", ""):
        with pytest.raises(SchematicEditError):
            do(["rsi(14) < 30"], "give", "rsi(14)", pin=0, text=bad)


def test_a_saved_expression_is_one_block_until_it_is_written_out() -> None:
    rule = ["$dip and high > low"]
    dip = draft(rule, SAVED.get).blocks[find(rule, "rsi(14) < 30 and close > open")]
    assert dip.edit is None  # its own parts, under it
    with pytest.raises(SchematicEditError, match="write it out"):
        do(rule, "remove", "rsi(14)")
    whole = next(i for i, b in enumerate(draft(rule, SAVED.get).blocks) if b.op == "$dip")
    with pytest.raises(SchematicEditError, match="write it out"):
        edited(rule, EDIT.validate_python({"do": "wire", "block": whole, "pin": 0}), SAVED.get)
    got = edited(rule, EDIT.validate_python({"do": "write_out", "block": whole}), SAVED.get)
    assert got.texts == ["(rsi($n) < 30 and close > open) and high > low"]
    assert do(got.texts, "give", "rsi(14)", pin=0, text="7").texts == [
        "(rsi(7) < 30 and close > open) and high > low"
    ]


def test_a_saved_number_stays_its_name() -> None:
    """In a parameter, a weight, under a minus and under two; what is under it is no loose part."""
    for text in (
        "change(close, 5) < -$n and volume > 0",
        "change(close, 5) < --$n",
        "change(close, 5) > 0 and score(close > open, $n, rsi(14) < 30, -$n) >= 2",
    ):
        got = do([text], "give", "change(close, 5)", pin=1, text="6")
        assert got.texts == [text.replace("5", "6").replace("--", "")]
    assert do(["score(close > open, 1, high > low, 1) >= 2"], "give",
              "score(close > open, 1, high > low, 1)", pin=1, text="-$n"
              ).texts == ["score(close > open, -$n, high > low, 1) >= 2"]  # fmt: skip
    got = do(["$dip and high > low"], "remove", "$dip")
    assert got.texts == ["_truth1 and high > low"]


def test_a_minus_of_a_number_is_a_number() -> None:
    got = do(["-_number < rsi(14)"], "wire", "-_", pin=0, text="5")
    assert (got.texts, shown(got)) == (["-5 < rsi(14)"], "-5 < rsi(14)")
    with pytest.raises(SchematicEditError, match="a number"):
        do(["close > open", "-_number"], "wire", "-_", pin=0, text="5")


def test_what_cannot_be_changes_nothing_and_says_why() -> None:
    rule = ["rsi(14) < 30 and close > open"]
    for what, at, more, says in (
        ("wire", "rsi(14) < 30", {"pin": 0, "source": rule[0]}, "cannot read itself"),
        ("wire", "rsi(14) < 30", {"pin": 0, "text": "close > open"}, "."),
        ("wire", "rsi(14) < 30", {"pin": 0, "text": "close >"}, "."),
        ("wire", "rsi(14) < 30", {"pin": 7, "text": "close"}, "no such input"),
        ("wire", "rsi(14)", {"pin": 0, "text": "close"}, "no such input"),
        ("give", "rsi(14)", {"pin": 40, "text": "5"}, "no such parameter"),
        ("give", "rsi(14)", {"pin": 0, "text": "0"}, "."),
        ("change", "rsi(14) < 30", {"op": "and"}, "cannot be changed"),
        ("remove", "Result", {}, "result stays"),
        ("write_out", "rsi(14)", {}, "Only a saved expression"),
    ):
        with pytest.raises(SchematicEditError, match=says) as e:
            do(rule, what, at, **more)
        assert not str(e.value).startswith("col ")


def test_an_empty_pin_is_refused_wherever_an_expression_is_read() -> None:
    for text in ("_truth", "_truth1 and close > open", "rsi(14) < _number"):
        with pytest.raises(ExpressionError, match="unknown name '_"):
            compile_expression(text, Interval.D1)
