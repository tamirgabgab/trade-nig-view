---
name: chartlab-brief
description: "A morning brief of a ChartLab watchlist: each symbol's move from yesterday's close and its age, the newest headlines, the trading halts and the regime on daily bars. Use when the user asks what happened on their watchlist."
argument-hint: "[--watchlist NAME] [--headlines 3] [--no-regime]"
---
# /chartlab-brief

## When to use
The user asks for a brief, a summary of their watchlist, or what moved.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/quotes`, `GET /api/news`, `GET /api/halts`, `GET /api/regime` (and the watchlists, the settings and the ticks).

## Inputs
The newest watchlist by default.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it (`--no-regime` when the user wants it fast).
2. Give the moves, then the headlines, the halts and the regimes.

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
