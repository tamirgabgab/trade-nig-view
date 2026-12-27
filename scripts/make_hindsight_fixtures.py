"""Record the answers of a linear programme for the hindsight search's tests (MX1, ADR 0279).

The search says that each shekel has one best route and that nothing is gained by splitting it. A
linear programme (HiGHS) may split every sum any way it likes, over the same invented legs, so an
equal answer proves it. ``scipy`` is not a dependency of ChartLab: it is brought for this run only.

    cd backend; uv run --with scipy python ../scripts/make_hindsight_fixtures.py

Writes ``tests/fixtures/hindsight/lp.json``. The legs are drawn, rounded and saved with the answer, so
the tests need neither this script nor ``scipy``.
"""

import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

OUT = Path(__file__).parents[1] / "backend" / "tests" / "fixtures" / "hindsight" / "lp.json"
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


if __name__ == "__main__":
    cases = [case(seed) for seed in range(CASES)]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps([{**c, "answer": answer(c)} for c in cases], separators=(",", ":"))
    OUT.write_text(
        text.replace('},{"money"', '},\n{"money"') + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{OUT}: {CASES} cases")
