---
name: chartlab-backtest
description: "ChartLab's backtest of a strategy on one symbol (B3) with the honest metrics beside buy-and-hold and the hindsight ceiling, then its luck (B4): the resampled spread, the probabilistic and the deflated Sharpe over the trials. Use when the user asks how a strategy did."
argument-hint: "STRATEGY SYMBOL [--interval 1D] [--profile swing]"
---
# /chartlab-backtest

## When to use
The user asks how a strategy did on a symbol and whether it may be luck.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/backtest`, `POST /api/evaluate/luck` (and the strategies and the settings).

## Inputs
With the API's default costs and sizing; the Strategy tab's own form may differ.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the metrics table, the luck lines and the trials line.
3. Say that the runs were counted among the trials of these rules on the symbol.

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
