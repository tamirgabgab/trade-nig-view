"""Scalar golden models of the expression language's functions (NT3, ADR 0166): one Python loop a
bar, written from the formulas in ``app.analysis.expr_eval``'s docstring, sharing no code with it.
A NaN in what a value reads gives NaN; three-valued truths are 1.0, 0.0 or NaN."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from itertools import product

NAN = float("nan")
EQUAL = 1e-9


def _ok(*xs: float) -> bool:
    return all(math.isfinite(x) for x in xs)


def lag(x: Sequence[float], k: int) -> list[float]:
    return [x[t - k] if t >= k else NAN for t in range(len(x))]


def change(x: Sequence[float], k: int) -> list[float]:
    return [x[t] - x[t - k] if t >= k and _ok(x[t], x[t - k]) else NAN for t in range(len(x))]


def pct(x: Sequence[float], k: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        if t >= k and _ok(x[t], x[t - k]) and x[t - k] != 0:
            out.append(100.0 * (x[t] / x[t - k] - 1.0))
        else:
            out.append(NAN)
    return out


def _window(x: Sequence[float], t: int, n: int) -> list[float] | None:
    if t < n - 1:
        return None
    w = [x[t - i] for i in range(n)]
    return w if _ok(*w) else None


def mean(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, t, n)
        out.append(NAN if w is None else sum(w) / n)
    return out


def std(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, t, n)
        if w is None:
            out.append(NAN)
            continue
        mu = sum(w) / n
        out.append(math.sqrt(sum((v - mu) ** 2 for v in w) / n))
    return out


def zscore(x: Sequence[float], n: int) -> list[float]:
    mu, sigma = mean(x, n), std(x, n)
    out: list[float] = []
    for t in range(len(x)):
        if _ok(x[t], mu[t], sigma[t]) and sigma[t] > 1e-12 * abs(mu[t]):
            out.append((x[t] - mu[t]) / sigma[t])
        else:
            out.append(NAN)
    return out


def highest(x: Sequence[float], n: int) -> list[float]:
    return [NAN if (w := _window(x, t, n)) is None else max(w) for t in range(len(x))]


def lowest(x: Sequence[float], n: int) -> list[float]:
    return [NAN if (w := _window(x, t, n)) is None else min(w) for t in range(len(x))]


def slope(x: Sequence[float], n: int) -> list[float]:
    """The ordinary least-squares slope of the window against 0..n-1 (oldest first)."""
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, t, n)
        if w is None:
            out.append(NAN)
            continue
        ys = list(reversed(w))  # oldest first
        jbar = (n - 1) / 2
        ybar = sum(ys) / n
        num = sum((j - jbar) * (y - ybar) for j, y in enumerate(ys))
        den = sum((j - jbar) ** 2 for j in range(n))
        out.append(num / den)
    return out


def truth(cond: bool | None) -> float:
    return NAN if cond is None else (1.0 if cond else 0.0)


def compare(op: str, a: Sequence[float], b: Sequence[float]) -> list[float]:
    out: list[float] = []
    for x, y in zip(a, b, strict=True):
        if not _ok(x, y):
            out.append(NAN)
            continue
        out.append(
            truth(
                {
                    "<": x < y,
                    "<=": x <= y,
                    ">": x > y,
                    ">=": x >= y,
                    "==": abs(x - y) <= EQUAL,
                    "!=": abs(x - y) > EQUAL,
                }[op]
            )
        )
    return out


def rising(x: Sequence[float], n: int) -> list[float]:
    return compare(">", x, lag(x, n))


def falling(x: Sequence[float], n: int) -> list[float]:
    return compare("<", x, lag(x, n))


def cross(a: Sequence[float], b: Sequence[float], above: bool) -> list[float]:
    out: list[float] = [NAN]
    for t in range(1, len(a)):
        if not _ok(a[t], b[t], a[t - 1], b[t - 1]):
            out.append(NAN)
        elif above:
            out.append(truth(a[t] > b[t] and a[t - 1] <= b[t - 1]))
        else:
            out.append(truth(a[t] < b[t] and a[t - 1] >= b[t - 1]))
    return out[: len(a)]


def kleene_and(xs: Sequence[Sequence[float]]) -> list[float]:
    out: list[float] = []
    for vs in zip(*xs, strict=True):
        if any(v == 0 for v in vs):
            out.append(0.0)
        elif all(v == 1 for v in vs):
            out.append(1.0)
        else:
            out.append(NAN)
    return out


def kleene_or(xs: Sequence[Sequence[float]]) -> list[float]:
    out: list[float] = []
    for vs in zip(*xs, strict=True):
        if any(v == 1 for v in vs):
            out.append(1.0)
        elif all(v == 0 for v in vs):
            out.append(0.0)
        else:
            out.append(NAN)
    return out


def kleene_not(x: Sequence[float]) -> list[float]:
    return [NAN if math.isnan(v) else 1.0 - v for v in x]


def within(c: Sequence[float], n: int) -> list[float]:
    """Kleene's or of the last n bars; a bar before the first is undecided."""
    out: list[float] = []
    for t in range(len(c)):
        w = [c[t - i] if t >= i else NAN for i in range(n)]
        out.append(1.0 if any(v == 1 for v in w) else 0.0 if all(v == 0 for v in w) else NAN)
    return out


def count(c: Sequence[float], n: int) -> list[float]:
    return [NAN if (w := _window(c, t, n)) is None else float(sum(w)) for t in range(len(c))]


def bars_since(c: Sequence[float], n: int = 100) -> list[float]:
    """Walk back from t until a true bar; an undecided one on the way, or none in n, is NaN."""
    out: list[float] = []
    for t in range(len(c)):
        i = 0
        while i < n and i <= t and c[t - i] == 0:
            i += 1
        out.append(float(i) if i < n and i <= t and c[t - i] == 1 else NAN)
    return out


def since(op: str, c: Sequence[float], n: int, k: float) -> list[float]:
    """``bars_since(c, n) op k``: with every one of the n bars false the count is n or more, and
    the comparison is decided when all of n, n + 1, ... agree (checked well past k)."""
    out: list[float] = []
    for t, i in enumerate(bars_since(c, n)):
        w = _window(c, t, n)
        if not math.isnan(i):
            out.append(compare(op, [i], [k])[0])
        elif w is not None and all(v == 0 for v in w):
            verdicts = {compare(op, [float(m)], [k])[0] for m in range(n, n + 300)}
            out.append(verdicts.pop() if len(verdicts) == 1 else NAN)
        else:
            out.append(NAN)
    return out


def held(c: Sequence[float], n: int) -> list[float]:
    """Kleene's and of the last n bars; a bar before the first is undecided."""
    out: list[float] = []
    for t in range(len(c)):
        w = [c[t - i] if t >= i else NAN for i in range(n)]
        out.append(0.0 if any(v == 0 for v in w) else 1.0 if all(v == 1 for v in w) else NAN)
    return out


def score(cs: Sequence[Sequence[float]], weights: Sequence[float]) -> list[float]:
    out: list[float] = []
    for vs in zip(*cs, strict=True):
        s = 0.0
        for v, w in zip(vs, weights, strict=True):
            s += v * w  # an undecided condition is NaN, and so is the sum
        out.append(round(s, 9) if math.isfinite(s) else NAN)
    return out


def reaches(
    op: str, cs: Sequence[Sequence[float]], weights: Sequence[float], k: float
) -> list[float]:
    """``score op k``: every way to decide the undecided conditions is tried, and the comparison is
    decided when all of them agree (an equality: only when nothing is undecided)."""
    out: list[float] = []
    for vs in zip(*cs, strict=True):
        open_ = [i for i, v in enumerate(vs) if math.isnan(v)]
        verdicts: set[float] = set()
        for way in product((0.0, 1.0), repeat=len(open_)):
            full = list(vs)
            for i, v in zip(open_, way, strict=True):
                full[i] = v
            total = round(sum(v * w for v, w in zip(full, weights, strict=True)), 9)
            verdicts.add(compare(op, [total], [k])[0])
        sure = len(verdicts) == 1 and (op not in ("==", "!=") or not open_)
        out.append(verdicts.pop() if sure else NAN)
    return out


def at_least(k: int, cs: Sequence[Sequence[float]]) -> list[float]:
    out: list[float] = []
    for vs in zip(*cs, strict=True):
        yes, unknown = sum(1 for v in vs if v == 1), sum(1 for v in vs if math.isnan(v))
        out.append(1.0 if yes >= k else 0.0 if yes + unknown < k else NAN)
    return out


def schmitt(x: Sequence[float], on: float, off: float, n: int = 100) -> list[float]:
    """Walk back from t to the last bar outside the band; an undecided one on the way, or none in
    n bars, is NaN."""
    out: list[float] = []
    low, high = min(on, off), max(on, off)
    for t in range(len(x)):
        i = 0
        while i < n and i <= t and low <= x[t - i] <= high:
            i += 1
        if i == n or i > t or math.isnan(x[t - i]):
            out.append(NAN)
        else:
            out.append(truth((x[t - i] < low) == (on < off)))
    return out


def then(
    a: Sequence[float],
    b: Sequence[float],
    n: int,
    least: int = 1,
    guard: Sequence[float] | None = None,
) -> list[float]:
    """b now, and a on one of the ``least`` to n bars before it, the guard true on every bar from
    that one to this: each of those bars is tried, and one that holds is enough."""

    def at(x: Sequence[float], i: int) -> float:
        return x[i] if i >= 0 else NAN

    def both(xs: list[float]) -> float:
        return 0.0 if 0 in xs else 1.0 if all(x == 1 for x in xs) else NAN

    out: list[float] = []
    for t in range(len(b)):
        ways = [
            both([at(a, t - i), *(at(guard, t - j) for j in range(i + 1) if guard is not None)])
            for i in range(least, n + 1)
        ]
        found = 1.0 if 1 in ways else 0.0 if all(w == 0 for w in ways) else NAN
        out.append(both([b[t], found]))
    return out


def _back_to(c: Sequence[float], t: int, n: int) -> int | None:
    """The last bar where c is true, one of the n up to t, no undecided one after it."""
    for i in range(t, max(t - n, -1), -1):
        if c[i] != 0:
            return i if c[i] == 1 else None
    return None


def value_when(c: Sequence[float], x: Sequence[float], n: int = 100) -> list[float]:
    at = [_back_to(c, t, n) for t in range(len(c))]
    return [NAN if e is None else x[e] for e in at]


def _since(
    c: Sequence[float], x: Sequence[float], n: int, f: Callable[[Sequence[float]], float]
) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        e = _back_to(c, t, n)
        w = [NAN] if e is None else x[e : t + 1]
        out.append(NAN if any(math.isnan(v) for v in w) else f(w))
    return out


def highest_since(c: Sequence[float], x: Sequence[float], n: int = 100) -> list[float]:
    return _since(c, x, n, max)


def lowest_since(c: Sequence[float], x: Sequence[float], n: int = 100) -> list[float]:
    return _since(c, x, n, min)


def count_since(c: Sequence[float], r: Sequence[float], n: int = 100) -> list[float]:
    """The bars after r's on which c is true: r's own bar does not count, so it may be undecided."""
    after = [0.0 if v == 1 else w for v, w in zip(r, c, strict=True)]
    return _since(r, after, n, sum)


def toggle(c: Sequence[float], r: Sequence[float], n: int = 100) -> list[float]:
    """A bit turned on every bar where c is true, and cleared where r is."""
    out: list[float] = []
    q, age = NAN, n
    for x, reset in zip(c, r, strict=True):
        if reset == 1:
            q, age = 0.0, 0
        else:
            q, age = NAN if math.isnan(reset) or math.isnan(x) else 1 - q if x == 1 else q, age + 1
        out.append(q if age < n else NAN)
    return out


def latch(
    on: Sequence[float], off: Sequence[float], n: int = 100, both: str = "reset"
) -> list[float]:
    """The flip-flop bar by bar: its bit and how many bars ago an input last decided it."""
    out: list[float] = []
    q, age = NAN, n
    for s, r in zip(on, off, strict=True):
        age += 1
        if s == 1 and r == 1 and both == "toggle":
            q = 1 - q
        elif s != 0 or r != 0:
            age = 0
            if (r == 1 and both == "reset") or (r == 1 and s == 0):
                q = 0.0
            elif (s == 1 and both == "set") or (s == 1 and r == 0):
                q = 1.0
            else:
                q = NAN
        out.append(q if age < n else NAN)
    return out


def rose(c: Sequence[float]) -> list[float]:
    return [
        0.0 if v == 0 or p == 1 else 1.0 if v == 1 and p == 0 else NAN
        for p, v in zip([NAN, *c], c, strict=False)
    ]


def fell(c: Sequence[float]) -> list[float]:
    return rose([1 - v for v in c])


def choose(c: Sequence[float], a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [x if v == 1 else y if v == 0 else NAN for v, x, y in zip(c, a, b, strict=True)]


def percentile_rank(x: Sequence[float], n: int) -> list[float]:
    """% of the n values before t that are at most the one at t."""
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, t, n + 1)
        out.append(NAN if w is None else 100.0 * sum(1 for v in w[1:] if v <= w[0]) / n)
    return out


def clip(x: Sequence[float], lo: Sequence[float], hi: Sequence[float]) -> list[float]:
    out: list[float] = []
    for v, a, b in zip(x, lo, hi, strict=True):
        out.append(NAN if not _ok(v, a, b) or a > b else a if v < a else b if v > b else v)
    return out


def elementwise(f: str, x: Sequence[float]) -> list[float]:
    out: list[float] = []
    for v in x:
        if not math.isfinite(v) or (f == "log" and v <= 0) or (f == "sqrt" and v < 0):
            out.append(NAN)
        else:
            sign = 0.0 if v == 0 else math.copysign(1.0, v)
            out.append(
                sign if f == "sign" else {"abs": abs, "log": math.log, "sqrt": math.sqrt}[f](v)
            )
    return out


def days_to(days: Sequence[int], off: set[int], first: int, last: int) -> list[float]:
    """Calendar days from each bar's day to the next day in ``off`` after it (NaN outside the
    known ``first..last``, or with none ahead)."""
    top = max(off)
    out: list[float] = []
    for d in days:
        if not first <= d <= last or d >= top:
            out.append(NAN)
            continue
        e = d + 1
        while e not in off:
            e += 1
        out.append(float(e - d))
    return out
