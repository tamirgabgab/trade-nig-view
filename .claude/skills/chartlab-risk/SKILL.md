---
name: chartlab-risk
description: "ChartLab's volatility and tail risk of a symbol: the volatility cone with its forecast and squeeze, VaR and ES by method, and their out-of-sample backtests. Use when the user asks how risky or volatile a symbol is."
argument-hint: "SYMBOL [--interval 1D]"
---
# /chartlab-risk

## When to use
The user asks about a symbol's volatility, VaR or expected shortfall.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/volatility`, `GET /api/risk` (and the settings and the tick).

## Inputs
The symbol; `--interval`.

What it sends from the saved Settings, as the screen does: Settings › Calculations' VaR levels (sent only when not the default 90/95/99 %), as the Risk card.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the cone, then the VaR and ES the user asked about, and the backtests that say whether the model held.

## Rules (every ChartLab skill)
- Print what the script prints. Every number comes from ChartLab's API unchanged, written as the
  screen writes it (Settings › Numbers); never compute, round again, or add a number of your own.
- Keep the honest wording: a rule "matched", never "a buy"; a stop is "a plan, not a guarantee";
  every price shows its age; it is not investment advice.
- If the script says ChartLab is not running, say that in one line and stop: do not guess numbers.
- If ChartLab refused the request, give its reason as it is and what to type instead.
- `--json` prints the API's answers as they are, for a question the table does not answer.

## Never
- Never call a broker, a trading, account or order endpoint, or any host but `127.0.0.1:8000`.
  Paper only.
- Never read, print or send API keys or `.env`.
- Never write the agents' journals or accounts, the drawings, the settings or anything else of
  the app's outside this skill's own writes.
