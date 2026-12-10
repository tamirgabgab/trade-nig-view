---
name: chartlab-scan
description: "ChartLab's screener (B5): one strategy's rules on the last closed bar of every symbol of a watchlist, which rule matched, the last entry, the regime and the volatility's percentile. Use when the user asks which symbols match a strategy now."
argument-hint: "STRATEGY [--watchlist NAME] [--interval 1D] [--profile swing] [--forecast]"
---
# /chartlab-scan

## When to use
The user asks which watchlist symbols match a strategy's rules on the last closed bar.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/watchlist/screen` (and the watchlists, the strategies and the settings).

## Inputs
The newest watchlist by default.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it with the strategy's name (a saved one, an example, or a Python file's module).
2. Give the table; a match is a rule, not a buy.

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
