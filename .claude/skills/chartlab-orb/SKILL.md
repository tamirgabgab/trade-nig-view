---
name: chartlab-orb
description: "ChartLab's opening-range breakout scan (DT6) of a watchlist or the universe, with Settings › Day trading's scan and entry window: each symbol's state today, the level, the last close and its age. Use for 'which symbols broke their opening range'."
argument-hint: "[--watchlist NAME | --universe] [--side long|short|both]"
---
# /chartlab-orb

## When to use
The user asks which symbols are waiting, triggered or expired on the opening-range breakout today.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/scan/orb` (and the watchlists, the settings and the ticks).

## Inputs
The newest watchlist by default; `--watchlist NAME`, or `--universe`.

What it sends from the saved Settings, as the screen does: Settings › Day trading › Scan and Pre-trade check (its entry window); `--side` and `--universe` override the scan's.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the table; say how partial the scan was and the survivorship line.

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
