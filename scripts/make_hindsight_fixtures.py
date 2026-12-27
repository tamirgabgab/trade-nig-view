"""Record the answers of a linear programme for the hindsight search's tests (MX1, MX4, ADR 0279,
0283).

The search says that each shekel has one best route and that nothing is gained by splitting it. A
linear programme (HiGHS) may split every sum any way it likes, over the same invented legs, so an
equal answer proves it. ``scipy`` is not a dependency of ChartLab: it is brought for this run only.

    cd backend; uv run --with scipy python ../scripts/make_hindsight_fixtures.py

Writes ``tests/fixtures/hindsight/lp.json``, and ``kept.json``: the most an account leaves when each
stock's share is kept in a range on every switch day (MX4). What is drawn is rounded and saved with
the answer, so the tests need neither this script nor ``scipy``.
"""

import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

OUT = Path(__file__).parents[1] / "backend" / "tests" / "fixtures" / "hindsight" / "lp.json"
KEPT = OUT.with_name("kept.json")
CASES = 16


def case(seed: int) -> dict[str, object]:
    rng = np.random.default_rng(seed)
    n = int(rng.integers(5, 11))
    buys = np.flatnonzero(rng.random(n - 1) < 0.7)
    sells = np.append(np.flatnonzero(rng.random(n - 1) < 0.7), n - 1)
    cash = np.triu(1.02 ** (np.arange(n)[None, :] - np.arange(n)[:, None]), 1)
    stocks = []
    for a in range(4):
        path = np.exp(np.cumsum(rng.normal(0.01, 0.12, n)))
        gross = path[sells][None, :] / path[buys][:, None]
        net = np.where(gross > 1, 1 + 0.75 * (gross - 1), gross) * 0.998
        stocks.append(
            {
                "dollars": a % 2 == 0,
                "net": np.round(np.where(sells > buys[:, None], net, 0.0), 6).tolist(),
            }
        )
    return {
        "money": (rng.integers(0, 4, n) * np.append(np.ones(n - 1), 0.0) * 100.0).tolist(),
        "keep": [1.0, 0.99, 0.95, 0.9][seed % 4],
        "buys": buys.tolist(),
        "sells": sells.tolist(),
        "cash": np.round(cash, 6).tolist(),
        "stocks": stocks,
    }


def answer(c: dict) -> float:
    """The most that can reach the last node: shekels are nodes 0..n-1, dollars n..2n-1."""
    n, keep = len(c["cash"]), c["keep"]
    flows = [(i, j, c["cash"][i][j]) for i in range(n) for j in range(i + 1, n)]
    flows += [(n + i, i, keep) for i in range(n)]
    for stock in c["stocks"]:
        for i, row in zip(c["buys"], stock["net"], strict=True):
            for j, net in zip(c["sells"], row, strict=True):
                if net > 0 and stock["dollars"]:
                    flows += [(i, n + j, keep * net), (n + i, n + j, net)]
                elif net > 0:
                    flows.append((i, j, net))
    balance = np.zeros((2 * n, len(flows) + 1))
    for k, (out, into, gain) in enumerate(flows):
        balance[out, k] += 1.0
        balance[into, k] -= gain
    balance[n - 1, -1] = 1.0  # what is left at the end
    cost = np.zeros(len(flows) + 1)
    cost[-1] = -1.0
    found = linprog(cost, A_eq=balance, b_eq=[*c["money"], *([0.0] * n)], method="highs")
    assert found.success, found.message
    return -float(found.fun)


def kept_case(seed: int) -> dict[str, object]:
    """Stocks on random paths and a range of each one's share. Every third plan also buys between
    its switch days."""
    rng = np.random.default_rng(seed + 500)
    n, stocks = int(rng.integers(5, 9)), int(rng.integers(2, 5))
    switches = [0, *(1 + np.flatnonzero(rng.random(n - 2) < (0.5 if seed % 3 == 0 else 1.0)))]
    paths = np.exp(np.cumsum(rng.normal(0.03, 0.2, (stocks, n)), axis=1))
    return {
        "money": [300.0, *(rng.integers(0, 4, n - 2) * 100.0).tolist(), 0.0],
        "buys": [*range(n - 1)],
        "switches": [int(x) for x in switches],
        "paths": np.round(paths, 6).tolist(),
        "buy": 0.001, "sell": 0.002, "tax": [0.25, 0.0][seed % 4 == 3],
        "least": rng.choice([0.0, 0.1], stocks).tolist(),
        "most": rng.choice([0.4, 0.5, 0.7], stocks).tolist(),
    }  # fmt: skip


def kept_answer(c: dict) -> float:
    """The most that can reach the last day. A variable is the shekels put in one stock (or cash,
    the last) on one day and sold on another. On a switch day the range is of what is held, on
    another buying day of what is put in."""
    n = len(c["money"])
    paths = np.array([*c["paths"], [1.0] * n])
    cash = len(paths) - 1
    flows = [
        (a, i, j)
        for a in range(cash + 1)
        for i in c["buys"]
        for j in range(i + 1, n)
        if a == cash or j in c["switches"] or j == n - 1
    ]

    def worth(a: int, i: int, day: int) -> float:
        return paths[a, day] / paths[a, i] / (1.0 if a == cash else 1.0 + c["buy"])

    def net(a: int, i: int, j: int) -> float:
        left = worth(a, i, j) * (1.0 if a == cash else 1.0 - c["sell"])
        return left - c["tax"] * max(left - 1.0, 0.0)

    balance = np.zeros((n - 1, len(flows)))
    for k, (a, i, j) in enumerate(flows):
        balance[i, k] += 1.0
        if j < n - 1:
            balance[j, k] -= net(a, i, j)
    rows = []
    for day in c["buys"]:
        held = np.array(
            [
                (worth(a, i, day) if i <= day < j else 0.0) if day in c["switches"] else i == day
                for a, i, j in flows
            ],
            dtype=float,
        )
        for s, (least, most) in enumerate(zip(c["least"], c["most"], strict=True)):
            mine = np.array([a == s for a, _, _ in flows])
            rows += [held * (mine - most), held * (least - mine)]
    gain = [-net(a, i, j) if j == n - 1 else 0.0 for a, i, j in flows]
    found = linprog(
        gain, A_ub=np.array(rows), b_ub=np.zeros(len(rows)), A_eq=balance, b_eq=c["money"][:-1],
        method="highs",
    )  # fmt: skip
    assert found.success, found.message
    return -float(found.fun)


def write(path: Path, cases: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(cases, separators=(",", ":"))
    path.write_text(
        text.replace('},{"money"', '},\n{"money"') + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{path}: {len(cases)} cases")


if __name__ == "__main__":
    write(OUT, [{**c, "answer": answer(c)} for c in map(case, range(CASES))])
    write(KEPT, [{**c, "answer": kept_answer(c)} for c in map(kept_case, range(CASES))])
