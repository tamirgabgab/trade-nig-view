---
name: chartlab-session
description: "ChartLab's session clock (DT2) on a Trade plan: the paths from the same time of day, each closed at flat-by, all the history and a recent window. Use for an intraday trade's odds tied to the time of day."
argument-hint: "SYMBOL --interval 5m --h 12 [--k 2 --flat-by 15:55 --recent-days 60]"
---
# /chartlab-session

## When to use
An intraday plan, when the user asks how trades entered at this time of day went, or how many were still open at flat-by.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/trade-plan` with `same_time` (and the drawing, the settings and the tick).

## Inputs
The entry, stop and target come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` override it, and with no drawing they are required. The drawing keeps no holding time or interval: type `--interval` and `--h` (the box's width in bars) as the chart shows them. `--k`, `--flat-by` and `--recent-days` default to Settings › Day trading's Session clock and Setup history's intraday window, as the Plan tab sends them with Same time of day; on daily bars no clock is sent, as the screen offers none.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it with the symbol, an intraday `--interval` and `--h`.
2. Give both tables and the flat-by line.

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
