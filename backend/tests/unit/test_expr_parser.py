"""The expression language's parser (NT3, ADR 0166): valid texts and their canonical text (a round
trip gives the same tree), errors with their column, the limits, saved expressions and cycles."""

from __future__ import annotations

import pytest

from app.analysis.expr import (
    MAX_DEPTH,
    MAX_LENGTH,
    MAX_NODES,
    Binary,
    Call,
    ExpressionError,
    Logic,
    Num,
    Output,
    Then,
    Unary,
    parse,
    text_of,
)
from app.analysis.expr_eval import FUNCTIONS, NAMES, compile_expression
from app.indicators.catalog import CATALOG
from app.models.bars import Interval

USER = (
    "sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and "
    "rising(sma(50), 5) and rising(sma(200), 5)"
)


@pytest.mark.parametrize(
    "text",
    [
        USER,
        "bb(20, 2).upper",
        "mean(rsi(14), 50) > 60",
        "(1 + 2) * 3 - -4",
        "2 ** 3 ** 2",
        "-2 ** 2",
        "(-2) ** 2",
        "not (close > open or volume < 1e6)",
        "a + (b + c)",
        "a - (b - c)",
        "(a < b) == (c < d)",
        'ma(20, ma_type="ema") >= lag(close, 1)',
        "x and (y and z)",
        "not not x",
        "a then b within 5",
        "a then b within 5 then c within 10",
        "a then (b then c within 10) within 5",
        "(a then b within 5) and c",
        "not (a then b within 5) or c",
        "a or b then not c within 3",
        "a then within(b, 3) within (-5)",
        "count(a then b within 5, 20) >= 2",
        "a then b within 3 to 10",
        "a then b within 5 while c and d or not e then f within 2 to 4 while g",
        "a then b within 5 while (c then d within 2)",
        "(a then b within 5 while c) or d",
        'latch(a, b, 50, "toggle") and rose(c)',
        "if(a > b, a, b)",
        "a / b * c / d",
    ],
)
def test_the_canonical_text_parses_to_the_same_tree(text: str) -> None:
    tree = parse(text)
    assert parse(text_of(tree)) == tree
    assert text_of(parse(text_of(tree))) == text_of(tree)


def test_precedence_and_associativity() -> None:
    assert parse("2 ** 3 ** 2") == Binary(
        "**", Num(2, 1), Binary("**", Num(3, 6), Num(2, 11), 8), 3
    )
    tree = parse("-2 ** 2")
    assert isinstance(tree, Unary)
    assert isinstance(tree.x, Binary)  # -(2 ** 2), as Python
    tree = parse("1 - 2 - 3")
    assert isinstance(tree, Binary)
    assert isinstance(tree.a, Binary)  # (1 - 2) - 3
    tree = parse("a or b and c")
    assert isinstance(tree, Logic)
    assert tree.op == "or"
    tree = parse("a and b and c")
    assert isinstance(tree, Logic)
    assert len(tree.args) == 3  # one node: chains add no depth
    tree = parse("a or b then c within 5 then d within 9")
    assert isinstance(tree, Then)  # left to right, below every other operator
    assert isinstance(tree.a, Then)
    assert isinstance(tree.a.a, Logic)
    assert (tree.a.n, tree.n) == (Num(5, 22), Num(9, 38))
    tree = parse("bb(20, 2).upper")
    assert isinstance(tree, Output)
    assert isinstance(tree.base, Call)
    assert tree.name == "upper"


@pytest.mark.parametrize(
    ("text", "column", "says"),
    [
        ("", 1, "empty"),
        ("sma(20) >", 10, "expected a value"),
        ("sma(20", 7, "expected ',' or ')'"),
        ("close < open < high", 14, "do not chain"),
        ("close # 2", 7, "unexpected character '#'"),
        ("close @ 2", 7, "unexpected character '@'"),
        ("2abc", 2, "cannot run into a name"),
        ("'abc", 1, "quote is not closed"),
        ("ema(close, x=1, 2)", 17, "cannot follow a named one"),
        ("ema(length=1, length=2)", 15, "given twice"),
        ("close.x", 6, "a dot names an indicator's output"),
        ("close open", 7, "an operator or the end"),
        ("and close", 1, "needs a value before it"),
        ("$", 2, "name must follow $"),
        ("close \u00d7 2", 7, "unexpected character"),
        ("then b within 5", 1, "needs a value before it"),
        ("a then b", 9, "expected 'within' and a number of bars, found the end"),
        ("a then b and c", 15, "expected 'within'"),
        ("a then b within", 16, "expected a value, found the end"),
        ("a then b within 5 and c", 19, "put the sequence in parentheses"),
        ("a then b within 5 > 3", 19, "put the sequence in parentheses"),
        ("a within 5", 3, "unexpected 'within'"),
    ],
)
def test_errors_name_their_column(text: str, column: int, says: str) -> None:
    with pytest.raises(ExpressionError) as e:
        parse(text)
    assert e.value.column == column, e.value.detail
    assert says in e.value.detail
    assert e.value.detail.startswith(f"col {column}: ")


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("foo(1)", "unknown function 'foo'; functions: lag,"),
        ("closee > 1", "unknown name 'closee'; names: open,"),
        ("sma > 1", "sma needs parentheses"),
        ("bb(20, 2) > 1", "bb has several outputs: pick one"),
        ("bb(20).middle", "bb's output 'middle' does not exist"),
        ("rsi(14).rsi_ma", "is off with these parameters"),
        ("mean(close, 0)", "mean's length must be 1 to 250"),
        ("mean(close, 2.5)", "whole number"),
        ("mean(close, n)", "whole number"),
        ("slope(close, 1)", "slope's length must be 2 to 250"),
        ("close + (close > 1)", "'+' needs a number"),
        ("close and open", "'and' needs a true/false"),
        ("not close", "not needs a true/false"),
        ("hour > 10", "hour has no value on 1D bars"),
        ("obv() > 1", "reads the whole history"),
        ("avwap() > 1", "reads the whole history"),
        ("pivots().high > 1", "confirmed bars later"),
        ("vwap() > 1", "intraday bars only"),
        ("beta_vs() > 1", "reads other bars"),
        ("expr() > 1", "cannot be used inside an expression"),
        ("sma(20, 30, 40)", "takes no more numbers"),
        ("sma(sma(20))", "smooth an expression with mean or std"),
        ("sma(length=0)", "sma: 'length' must be >= 1"),
        ("sma(foo=1)", "no parameter 'foo'"),
        ("lag(close)", "lag takes 2 values, got 1"),
        ("min(close)", "min takes 2 to 8 values"),
        ('days_to("earnings")', 'days_to takes "holiday" or "early_close"'),
        ('"text" > 1', "a text value goes only into"),
        ("mean(mean(close, 200), 60)", "the windows add up to 258 bars"),
        ("rising(close, 3, x=1)", "takes its values by position"),
        ("close then open > 1 within 5", "'then' needs a true/false"),
        ("close > 1 then open within 5", "'then' needs a true/false"),
        ("close > 1 then open > 1 within 0", "within's bars must be 1 to 250"),
        ("close > 1 then open > 1 within 2.5", "whole number"),
        ("close > 1 then open > 1 within 200 then close > 2 within 51", "add up to 251 bars"),
        ("close > 1 then open > 1 within 5 to 3", "within's first number must be 1 to 3, got 5"),
        ("close > 1 then open > 1 within 0 to 3", "within's first number must be 1 to 3, got 0"),
        ("close > 1 then open > 1 within 1 to 251", "within's bars must be 1 to 250"),
        ("close > 1 then open > 1 within 3 to", "expected a value, found the end"),
        ("close > 1 then open > 1 within 5 while close", "'while' needs a true/false"),
        ("close > 1 then open > 1 within 200 while mean(close, 60) > 1", "add up to 259 bars"),
        ("latch(close > 1)", "latch takes 2 to 4 values, got 1"),
        ("latch(close > 1, close)", "latch needs a true/false"),
        ('latch(close > 1, close < 1, "both")', 'who wins on one bar: "reset", "set", "toggle"'),
        ("latch(close > 1, close < 1, 5, 6)", 'who wins on one bar: "reset", "set", "toggle"'),
        ('latch(close > 1, close < 1, "set", 5)', "who wins on one bar"),
        ("latch(close > 1, close < 1, 251)", "latch's bars must be 1 to 250"),
        ('toggle(close > 1, close < 1, "set")', "toggle's bars must be a whole number"),
        ("value_when(close, close > 1)", "value_when needs a true/false"),
        ("highest_since(close > 1, close > 2)", "highest_since needs a number"),
        ("count_since(close, close > 1)", "count_since needs a true/false"),
        ("lowest_since(close > 1, mean(close, 153))", "add up to 251 bars"),
        ("rose(close)", "rose needs a true/false"),
        ("fell(close > 1, 2)", "fell takes 1 values, got 2"),
        ("within(close, 5)", "within needs a true/false"),
        ("within(close > 1)", "within takes 2 values, got 1"),
        ("count(close > 1, 251)", "count's bars must be 1 to 250"),
        ("bars_since(close)", "bars_since needs a true/false"),
        ("bars_since(close > 1, 5, 6)", "bars_since takes 1 to 2 values, got 3"),
        ("bars_since(close > mean(close, 153))", "add up to 251 bars"),
        ("percentile_rank(close > 1, 5)", "percentile_rank needs a number"),
        ("percentile_rank(change(close, 1), 250)", "add up to 251 bars"),
        ("if(close, 1, 2)", "if needs a true/false"),
        ("if(close > 1, 1, close > 2)", "both be numbers or both true/false"),
        ("if(close > 1, 1)", "if takes 3 values, got 2"),
        ("clip(close, 5, 3)", "lowest value is above its highest"),
        ("then(close, 1)", "needs a value before it"),
    ],
)
def test_the_checks_say_what_is_allowed(text: str, says: str) -> None:
    with pytest.raises(ExpressionError) as e:
        compile_expression(text, Interval.D1)
    assert says in e.value.detail, e.value.detail


def test_the_users_line_compiles_with_its_lookback() -> None:
    c = compile_expression(USER, Interval.D1)
    # SMA 200's warm-up (199) plus its bar, plus rising's five bars.
    assert (c.kind, c.lookback, c.text) == ("bool", 205, USER)
    assert c.indicators == ("sma",)
    assert compile_expression("mean(rsi(14), 50)", Interval.D1).lookback == 15 + 49
    assert compile_expression("hour >= 10 and minute == 30", Interval.MIN5).kind == "bool"


def test_the_lookback_of_a_sequence_and_an_events_window() -> None:
    """``bars_since`` alone looks 100 bars back; the first side of ``then`` is read n bars back
    from the second."""
    for text, kind, lookback in (
        ("bars_since(close > 1)", "number", 100),
        ("bars_since(close > lag(close, 1), 20)", "number", 21),
        ("within(rsi(14) < 30, 5)", "bool", 15 + 4),
        ("rsi(14) < 30 then close > sma(20) within 5", "bool", 20),
        ("rsi(14) < 30 then close > sma(20) within 10", "bool", 25),
        ("close > 1 then close > 2 within 5 then close > 3 within 10", "bool", 16),
        ("percentile_rank(atr(14), 250)", "number", None),
        ("close > 1 then close > 2 within 3 to 10", "bool", 11),
        ("close > 1 then close > 2 within 5 while close > sma(20)", "bool", 25),
        ("latch(close > 1, close < 1)", "bool", 100),
        ('latch(close > sma(20), close < 1, 30, "set")', "bool", 49),
        ("value_when(close > 1, sma(20), 10)", "number", 29),
        ("value_when(close > 1, close > 2, 10)", "bool", 10),
        ("rose(close > sma(20))", "bool", 21),
    ):
        c = compile_expression(text, Interval.D1)
        assert (c.kind, c.text) == (kind, text)
        assert lookback is None or c.lookback == lookback, text


def test_a_choice_and_a_clip_of_prices_are_a_price() -> None:
    for text, price in (
        ("if(close > sma(200), sma(20), sma(50))", True),
        ("clip(close, sma(20), sma(50))", True),
        ("if(close > sma(200), sma(20), 1)", False),
        ("sign(close)", False),
        ("value_when(close > 1, high)", True),
        ("lowest_since(volume > 1, low, 50)", True),
        ("highest_since(close > 1, volume)", False),
        ("count_since(close > 1, close < 1)", False),
    ):
        assert compile_expression(text, Interval.D1).price is price, text


def test_no_function_or_name_hides_an_indicator() -> None:
    """Both are read before the catalog: a shared name would change what a saved text means."""
    assert not {*FUNCTIONS, *NAMES} & set(CATALOG)


def test_the_limits() -> None:
    with pytest.raises(ExpressionError, match=f"at most {MAX_LENGTH} characters"):
        parse("1+" * 300 + "1")
    deep = "(" * (MAX_DEPTH + 1) + "1" + ")" * (MAX_DEPTH + 1)
    with pytest.raises(ExpressionError, match=f"at most {MAX_DEPTH} levels"):
        parse(deep)
    assert parse("(" * (MAX_DEPTH - 1) + "1" + ")" * (MAX_DEPTH - 1)) == Num(1, MAX_DEPTH)
    with pytest.raises(ExpressionError, match=f"at most {MAX_NODES} parts"):
        # Within 500 characters only saved expressions reach the node cap.
        parse("$s and $s and $s and $s", {"s": " and ".join(["x"] * 60)}.get)
    with pytest.raises(ExpressionError, match="levels"):
        parse("-" * 30 + "x")
    with pytest.raises(ExpressionError, match="levels"):
        parse("not " * 30 + "x")
    with pytest.raises(ExpressionError, match="levels"):
        parse(" + ".join(["x"] * 25))  # a left-associative chain deepens the tree
    with pytest.raises(ExpressionError, match="levels"):
        parse("x" + " then x within 2" * 25)


def test_saved_expressions_expand_and_cycles_are_refused() -> None:
    saved = {"trend": "sma(20) > sma(50)", "up": "$trend and rising(sma(20), 5)",
             "loop": "$loop2", "loop2": "$loop and close > 1", "bad": "close >"}  # fmt: skip
    tree = parse("$up and close > open", saved.get)
    assert text_of(tree) == "(sma(20) > sma(50) and rising(sma(20), 5)) and close > open"
    with pytest.raises(ExpressionError, match=r"cannot use itself \(\$loop -> \$loop2 -> \$loop\)"):
        parse("$loop", saved.get)
    with pytest.raises(ExpressionError, match=r"no saved expression \$nope"):
        parse("close > 1 and $nope", saved.get)
    with pytest.raises(ExpressionError) as e:
        parse("close > 1 and $bad", saved.get)
    assert e.value.column == 15
    assert "in $bad, col 8" in e.value.detail
    with pytest.raises(ExpressionError, match="not available here"):
        parse("$trend")
