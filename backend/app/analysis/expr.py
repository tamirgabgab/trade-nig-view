r"""The expression language's syntax (NT3, ADR 0166): our own tokenizer and parser into a tree of
a closed set of nodes. Nothing here, or anywhere an expression goes, calls ``eval``, ``exec``,
``compile`` or ``ast``: a text is only ever read character by character, and a name only ever
looked up in fixed tables (``app.analysis.expr_eval``).

**Grammar** (lowest precedence first; ``and`` and ``or`` take any number of operands)::

    expr    := or ("then" or "within" postfix ("to" postfix)? ("while" or)?)*
    or      := and ("or" and)*
    and     := not ("and" not)*
    not     := "not" not | compare
    compare := sum (("<" | "<=" | ">" | ">=" | "==" | "!=") sum)?
    sum     := product (("+" | "-") product)*
    product := unary (("*" | "/") unary)*
    unary   := "-" unary | power
    power   := postfix ("**" unary)?          (right-associative: 2 ** 3 ** 2 = 2 ** 9)
    postfix := atom ("." NAME)?               (an indicator's output: bb(20, 2).upper)
    atom    := NUMBER | "true" | "false" | STRING | NAME | NAME "(" args? ")" | "$" NAME
             | "@" NAME | "(" expr ")"
    args    := arg ("," arg)*
    arg     := NAME "=" atom-or-unary | expr

``a then b within n`` (LK6) binds loosest and chains left to right: ``a then b within 5 then c
within 10`` is ``(a then b within 5) then c within 10``. To go on with ``and`` or a comparison after
it, put it in parentheses. ``within(c, n)`` is a function; the word after ``then``'s ``b`` is this
one's. LK11: ``within 3 to 10`` is a delay of 3 to 10 bars, and ``while c`` after the bars a
condition that holds from ``a``'s bar to ``b``'s; it takes all of ``c and d``, as ``b`` does.

``$name`` is a saved expression, replaced by its own tree when the text is parsed (a cycle is
refused). A comparison does not chain (``a < b < c`` is an error: write ``a < b and b < c``).
``@name`` is a value that a state machine remembers (LK14): a name like another, which only the
machine's own conditions know.

**Limits** (``MAX_LENGTH`` characters, ``MAX_DEPTH`` levels, ``MAX_NODES`` nodes, saved
expressions included): checked while parsing, before any recursion goes deeper, so a huge or
deeply nested text is refused with its column, never a ``RecursionError``. Every error names its
column (1-based) and what is allowed there.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from typing import NamedTuple

from app.errors import ChartLabError

MAX_LENGTH = 500
#: The size of a weight in a score (LK7), in the text and in a rule's group.
MAX_WEIGHT = 1000.0
MAX_DEPTH = 20
MAX_NODES = 200
MAX_STRING = 32

COMPARISONS = ("<=", ">=", "==", "!=", "<", ">")
KEYWORDS = frozenset({"and", "or", "not", "true", "false", "then"})
_SYMBOLS = (
    "**",
    "<=",
    ">=",
    "==",
    "!=",
    "+",
    "-",
    "*",
    "/",
    "<",
    ">",
    "(",
    ")",
    ",",
    ".",
    "=",
    "$",
)
ALLOWED = "letters, digits, _ . , ( ) + - * / ** < <= > >= == != = $ and quotes"


class ExpressionError(ChartLabError):
    """A text that is not an expression of the language (or breaks a limit), at ``column``."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_expression"

    def __init__(self, column: int, message: str) -> None:
        super().__init__(f"col {column}: {message}")
        self.column = column
        self.message = message

    def extra(self) -> dict[str, object]:
        return {"column": self.column}


# ------------------------------------------------------------------------------------- the nodes


@dataclass(frozen=True, slots=True)
class Num:
    value: float
    col: int


@dataclass(frozen=True, slots=True)
class Bool:
    value: bool
    col: int


@dataclass(frozen=True, slots=True)
class Str:
    value: str
    col: int


@dataclass(frozen=True, slots=True)
class Name:
    name: str
    col: int


@dataclass(frozen=True, slots=True)
class Call:
    name: str
    args: tuple[Node, ...]
    kwargs: tuple[tuple[str, Node], ...]
    col: int


@dataclass(frozen=True, slots=True)
class Output:
    base: Call
    name: str
    col: int


@dataclass(frozen=True, slots=True)
class Unary:
    op: str  # "-" or "not"
    x: Node
    col: int


@dataclass(frozen=True, slots=True)
class Binary:
    op: str  # + - * / ** and the comparisons
    a: Node
    b: Node
    col: int


@dataclass(frozen=True, slots=True)
class Logic:
    op: str  # "and" or "or"
    args: tuple[Node, ...]
    col: int


@dataclass(frozen=True, slots=True)
class Then:
    a: Node
    b: Node
    n: Node  # the bars after ``within`` (the last of them after ``to``)
    col: int
    least: Node | None = None  # the bars before ``to``
    guard: Node | None = None  # after ``while``


Node = Num | Bool | Str | Name | Call | Output | Unary | Binary | Logic | Then

# ------------------------------------------------------------------------------------ the tokens


@dataclass(frozen=True, slots=True)
class Token:
    kind: str  # "num", "name", "str", "sym", "end"
    text: str
    col: int

    @property
    def end(self) -> int:
        """The characters of the text up to this token's last one."""
        return self.col - 1 + len(self.text) + (2 if self.kind == "str" else 0)


def _is_name_start(c: str) -> bool:
    return c == "_" or ("a" <= c <= "z") or ("A" <= c <= "Z")


def _is_name_char(c: str) -> bool:
    return _is_name_start(c) or (c.isascii() and c.isdigit())


def tokenize(text: str) -> list[Token]:  # noqa: PLR0912, PLR0915 - one branch a token kind
    """The tokens of ``text`` (ASCII only; a string is letters, digits and ``_``, no escapes)."""
    if len(text) > MAX_LENGTH:
        raise ExpressionError(MAX_LENGTH + 1, f"too long: at most {MAX_LENGTH} characters")
    out: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        col = i + 1
        if c in " \t\r\n":
            i += 1
        elif c.isascii() and (c.isdigit() or (c == "." and i + 1 < n and text[i + 1].isdigit())):
            j = i
            while j < n and text[j].isascii() and text[j].isdigit():
                j += 1
            if j < n and text[j] == ".":
                j += 1
                while j < n and text[j].isascii() and text[j].isdigit():
                    j += 1
            if j < n and text[j] in "eE":
                k = j + 1
                if k < n and text[k] in "+-":
                    k += 1
                if k < n and text[k].isascii() and text[k].isdigit():
                    j = k
                    while j < n and text[j].isascii() and text[j].isdigit():
                        j += 1
            if j < n and _is_name_start(text[j]):
                raise ExpressionError(
                    j + 1, f"a number cannot run into a name ({text[i : j + 1]!r})"
                )
            out.append(Token("num", text[i:j], col))
            i = j
        elif _is_name_start(c) or c == "@":
            j = i + 1
            while j < n and _is_name_char(text[j]):
                j += 1
            out.append(Token("name", text[i:j], col))
            i = j
        elif c in "\"'":
            j = text.find(c, i + 1)
            if j < 0:
                raise ExpressionError(col, "a quote is not closed")
            body = text[i + 1 : j]
            if not body or len(body) > MAX_STRING or not all(_is_name_char(x) for x in body):
                raise ExpressionError(
                    col, f"a text value is letters, digits and _ (1 to {MAX_STRING})"
                )
            out.append(Token("str", body, col))
            i = j + 1
        else:
            sym = next((s for s in _SYMBOLS if text.startswith(s, i)), None)
            if sym is None:
                shown = c if c.isprintable() else repr(c)
                raise ExpressionError(col, f"unexpected character {shown!r}; allowed: {ALLOWED}")
            out.append(Token("sym", sym, col))
            i += len(sym)
    out.append(Token("end", "", n + 1))
    return out


# ------------------------------------------------------------------------------------ the parser

Saved = Callable[[str], "str | None"]


class Place(NamedTuple):
    """Where a part stands in the text it was typed in: its characters ``start`` to ``end`` (not
    included), without parentheses around it. A saved expression's parts stand at its ``$name``."""

    start: int
    end: int
    names: tuple[str, ...] = ()  # the saved expressions it is the whole of, outermost first
    minus: tuple[str, ...] = ()  # a negative number: those that its number without the - is of


class _Parser:
    def __init__(self, text: str, saved: Saved | None, stack: tuple[str, ...]) -> None:
        self.tokens = tokenize(text)
        self.at = 0
        self.saved = saved
        self.stack = stack  # the saved expressions being expanded (a cycle check)
        self.depth = 0
        self.nodes = 0
        self.places: dict[int, Place] = {}  # by the node's id(): the tree keeps its nodes alive
        self.home: Place | None = None  # of the $name whose text this is

    def put[N: Node](
        self, node: N, first: int, names: tuple[str, ...] = (), minus: tuple[str, ...] = ()
    ) -> N:
        """Notes where ``node``, just made, stands: from the token ``first`` to the last taken."""
        start, end = self.tokens[first].col - 1, self.tokens[self.at - 1].end
        if self.home is not None:
            start, end = self.home[:2]
        self.places[id(node)] = Place(start, end, names, minus)
        return node

    # --- helpers
    @property
    def tok(self) -> Token:
        return self.tokens[self.at]

    def take(self) -> Token:
        t = self.tokens[self.at]
        self.at += 1
        return t

    def is_sym(self, *syms: str) -> bool:
        return self.tok.kind == "sym" and self.tok.text in syms

    def is_word(self, word: str) -> bool:
        return self.tok.kind == "name" and self.tok.text == word

    def expect(self, sym: str, what: str) -> Token:
        if not self.is_sym(sym):
            raise ExpressionError(self.tok.col, f"expected {what}, found {self._shown()}")
        return self.take()

    def _shown(self) -> str:
        t = self.tok
        return "the end" if t.kind == "end" else repr(t.text)

    def count(self, col: int, more: int = 1) -> None:
        self.nodes += more
        if self.nodes > MAX_NODES:
            raise ExpressionError(col, f"too large: at most {MAX_NODES} parts")

    def deeper(self, col: int) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ExpressionError(col, f"nested too deep: at most {MAX_DEPTH} levels")

    # --- the grammar
    def parse(self) -> Node:
        node = self.expr()
        if self.tok.kind != "end":
            raise ExpressionError(
                self.tok.col, f"unexpected {self._shown()}: an operator or the end was expected"
            )
        return node

    def expr(self) -> Node:
        col, first = self.tok.col, self.at
        self.deeper(col)
        node = self.or_()
        added = 0  # a left-associative chain deepens the tree by one a link
        while self.is_word("then"):
            t = self.take()
            self.deeper(t.col)
            added += 1
            b = self.or_()
            if not self.is_word("within"):
                raise ExpressionError(
                    self.tok.col,
                    f"expected 'within' and a number of bars, found {self._shown()}: "
                    "a then b within 5",
                )
            self.take()
            n, least, guard = self.postfix(), None, None
            if self.is_word("to"):
                self.take()
                least, n = n, self.postfix()
            if self.is_word("while"):
                self.take()
                guard = self.or_()
            self.count(t.col)
            node = self.put(Then(node, b, n, t.col, least, guard), first)
            if self.is_word("and") or self.is_word("or") or self.is_sym(*COMPARISONS):
                raise ExpressionError(
                    self.tok.col, "put the sequence in parentheses: (a then b within 5) and c"
                )
        self.depth -= added + 1
        return node

    def or_(self) -> Node:
        return self.logic("or", self.and_)

    def logic(self, word: str, part: Callable[[], Node]) -> Node:
        col, first = self.tok.col, self.at
        args = [part()]
        while self.is_word(word):
            self.take()
            args.append(part())
        if len(args) == 1:
            return args[0]
        self.count(col)
        return self.put(Logic(word, tuple(args), col), first)

    def and_(self) -> Node:
        return self.logic("and", self.not_)

    def not_(self) -> Node:
        if self.is_word("not"):
            first, col = self.at, self.take().col
            self.deeper(col)
            x = self.not_()
            self.depth -= 1
            self.count(col)
            return self.put(Unary("not", x, col), first)
        return self.compare()

    def compare(self) -> Node:
        first = self.at
        a = self.sum()
        if self.is_sym(*COMPARISONS):
            t = self.take()
            b = self.sum()
            if self.is_sym(*COMPARISONS):
                raise ExpressionError(
                    self.tok.col, "comparisons do not chain: write a < b and b < c"
                )
            self.count(t.col)
            return self.put(Binary(t.text, a, b, t.col), first)
        return a

    def sum(self) -> Node:
        first = self.at
        a = self.product()
        added = 0  # a left-associative chain deepens the tree by one a link
        while self.is_sym("+", "-"):
            t = self.take()
            self.deeper(t.col)
            added += 1
            b = self.product()
            self.count(t.col)
            a = self.put(Binary(t.text, a, b, t.col), first)
        self.depth -= added
        return a

    def product(self) -> Node:
        first = self.at
        a = self.unary()
        added = 0  # a left-associative chain deepens the tree by one a link
        while self.is_sym("*", "/"):
            t = self.take()
            self.deeper(t.col)
            added += 1
            b = self.unary()
            self.count(t.col)
            a = self.put(Binary(t.text, a, b, t.col), first)
        self.depth -= added
        return a

    def unary(self) -> Node:
        if self.is_sym("-"):
            first, col = self.at, self.take().col
            self.deeper(col)
            x = self.unary()
            self.depth -= 1
            if isinstance(x, Num):  # a negative number is one number
                was = self.places[id(x)]
                return self.put(Num(-x.value, col), first, was.minus, was.names)
            self.count(col)
            return self.put(Unary("-", x, col), first)
        return self.power()

    def power(self) -> Node:
        first = self.at
        a = self.postfix()
        if self.is_sym("**"):
            t = self.take()
            self.deeper(t.col)
            b = self.unary()
            self.depth -= 1
            self.count(t.col)
            return self.put(Binary("**", a, b, t.col), first)
        return a

    def postfix(self) -> Node:
        first = self.at
        a = self.atom()
        if self.is_sym("."):
            t = self.take()
            if not isinstance(a, Call):
                raise ExpressionError(t.col, "a dot names an indicator's output: bb(20, 2).upper")
            name = self.tok
            if name.kind != "name":
                raise ExpressionError(name.col, "an output name must follow the dot")
            self.take()
            self.count(t.col)
            return self.put(Output(a, name.text, name.col), first)
        return a

    def atom(self) -> Node:  # noqa: PLR0911 - one return a token kind
        t, first = self.tok, self.at
        if t.kind == "num":
            self.take()
            self.count(t.col)
            try:
                value = float(t.text)
            except ValueError:  # pragma: no cover - the tokenizer only lets digits through
                raise ExpressionError(t.col, f"not a number: {t.text!r}") from None
            if not math.isfinite(value):
                raise ExpressionError(t.col, "a number must be finite")
            return self.put(Num(value, t.col), first)
        if t.kind == "str":
            self.take()
            self.count(t.col)
            return self.put(Str(t.text, t.col), first)
        if t.kind == "name":
            self.take()
            self.count(t.col)
            if t.text in ("true", "false"):
                return self.put(Bool(t.text == "true", t.col), first)
            if t.text in KEYWORDS:
                raise ExpressionError(t.col, f"{t.text!r} needs a value before it")
            if self.is_sym("("):
                return self.put(self.call(t), first)
            return self.put(Name(t.text, t.col), first)
        if self.is_sym("$"):
            return self.saved_expression()
        if self.is_sym("("):
            self.take()
            node = self.expr()
            self.expect(")", "')'")
            return node
        raise ExpressionError(t.col, f"expected a value, found {self._shown()}")

    def call(self, name: Token) -> Node:
        self.take()  # "("
        self.deeper(name.col)
        args: list[Node] = []
        kwargs: list[tuple[str, Node]] = []
        if not self.is_sym(")"):
            while True:
                nxt = self.tokens[min(self.at + 1, len(self.tokens) - 1)]
                if self.tok.kind == "name" and nxt.kind == "sym" and nxt.text == "=":
                    key = self.take()
                    self.take()  # "="
                    if any(k == key.text for k, _ in kwargs):
                        raise ExpressionError(key.col, f"{key.text!r} is given twice")
                    kwargs.append((key.text, self.unary()))
                else:
                    if kwargs:
                        raise ExpressionError(
                            self.tok.col, "a value by position cannot follow a named one"
                        )
                    args.append(self.expr())
                if not self.is_sym(","):
                    break
                self.take()
        self.expect(")", "',' or ')'")
        self.depth -= 1
        return Call(name.text, tuple(args), tuple(kwargs), name.col)

    def saved_expression(self) -> Node:
        first, col = self.at, self.take().col
        t = self.tok
        if t.kind != "name":
            raise ExpressionError(t.col, "a saved expression's name must follow $")
        self.take()
        name = t.text
        if self.saved is None:
            raise ExpressionError(col, f"${name}: saved expressions are not available here")
        if name in self.stack:
            chain = " -> ".join(f"${s}" for s in (*self.stack, name))
            raise ExpressionError(col, f"a saved expression cannot use itself ({chain})")
        text = self.saved(name)
        if text is None:
            raise ExpressionError(col, f"no saved expression ${name}")
        inner = _Parser(text, self.saved, (*self.stack, name))
        inner.depth, inner.nodes, inner.places = self.depth, self.nodes, self.places
        inner.home = self.home or Place(col - 1, t.end)
        try:
            node = inner.expr()
            if inner.tok.kind != "end":
                raise ExpressionError(inner.tok.col, f"unexpected {inner._shown()}")
        except ExpressionError as e:
            if e.message.startswith("in $"):
                raise ExpressionError(col, e.message) from None
            raise ExpressionError(col, f"in ${name}, col {e.column}: {e.message}") from None
        self.nodes = inner.nodes
        was = self.places[id(node)]
        return self.put(node, first, (name, *was.names), was.minus)


def parse(text: str, saved: Saved | None = None) -> Node:
    """The tree of ``text`` (module docstring); ``saved`` gives a saved expression's text by
    name."""
    return placed(text, saved)[0]


def placed(text: str, saved: Saved | None = None) -> tuple[Node, dict[int, Place]]:
    """The tree of ``text`` and where each of its nodes stands in it, by the node's ``id()`` (the
    tree must outlive the table)."""
    if not text.strip():
        raise ExpressionError(1, "empty: write an expression, e.g. sma(20) > sma(50)")
    parser = _Parser(text, saved, ())
    return parser.parse(), parser.places


# ------------------------------------------------------------------------- the canonical text

_PRECEDENCE = {"then": 0, "or": 1, "and": 2, "not": 3, **dict.fromkeys(COMPARISONS, 4),
               "+": 5, "-": 5, "*": 6, "/": 6, "neg": 7, "**": 8}  # fmt: skip
_ATOM = 9
_EXACT = 1e15  # below it a whole float prints as its integer exactly


def _number(v: float) -> str:
    return str(int(v)) if v.is_integer() and abs(v) < _EXACT else repr(v)


def _level(node: Node) -> int:  # noqa: PLR0911 - one return a node kind
    match node:
        case Then():
            return _PRECEDENCE["then"]
        case Logic(op=op):
            return _PRECEDENCE[op]
        case Unary(op="not"):
            return _PRECEDENCE["not"]
        case Unary():
            return _PRECEDENCE["neg"]
        case Binary(op=op):
            return _PRECEDENCE[op]
        case Num(value=v) if v < 0:
            return _PRECEDENCE["neg"]
        case _:
            return _ATOM


def text_of(node: Node) -> str:  # noqa: PLR0911 - one return a node kind
    """The canonical text of ``node`` (saved expressions already expanded): a watcher stores it,
    and parsing it gives the same tree."""

    def wrap(child: Node, least: int) -> str:
        s = text_of(child)
        return f"({s})" if _level(child) < least else s

    match node:
        case Num(value=v):
            return _number(v)
        case Bool(value=v):
            return "true" if v else "false"
        case Str(value=v):
            return f'"{v}"'
        case Name(name=n):
            return n
        case Call(name=n, args=args, kwargs=kwargs):
            parts = [text_of(a) for a in args] + [f"{k}={text_of(v)}" for k, v in kwargs]
            return f"{n}({', '.join(parts)})"
        case Output(base=base, name=n):
            return f"{text_of(base)}.{n}"
        case Unary(op="not", x=x):
            return f"not {wrap(x, _PRECEDENCE['not'])}"
        case Unary(x=x):
            return f"-{wrap(x, _PRECEDENCE['neg'] + 1)}"
        case Then(a=a, b=b, n=n, least=least, guard=guard):
            first = "" if least is None else f"{wrap(least, _ATOM)} to "
            held = "" if guard is None else f" while {wrap(guard, _PRECEDENCE['or'])}"
            later = wrap(b, _PRECEDENCE["or"])
            return f"{text_of(a)} then {later} within {first}{wrap(n, _ATOM)}{held}"
        case Logic(op=op, args=args):
            return f" {op} ".join(wrap(a, _PRECEDENCE[op] + 1) for a in args)
        case Binary(op="**", a=a, b=b):
            return f"{wrap(a, _ATOM)} ** {wrap(b, _PRECEDENCE['neg'])}"
        case Binary(op=op, a=a, b=b):
            p = _PRECEDENCE[op]
            left = p + 1 if op in COMPARISONS else p  # a comparison does not chain
            return f"{wrap(a, left)} {op} {wrap(b, p + 1)}"
