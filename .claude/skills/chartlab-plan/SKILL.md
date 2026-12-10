---
name: chartlab-plan
description: "ChartLab's Trade plan for an entry, a stop and a target: P(target first), P(stop first), E[R] and Kelly from every past path at today's volatility, with the walk-forward calibration. Use when the user asks for the odds or the expected R of a planned trade in ChartLab."
argument-hint: "SYMBOL --interval 5m --h 12 [--entry P --stop P --target P --time T]"
---
# /chartlab-plan

## When to use
The user asks how a planned trade on a ChartLab symbol has played out in the past: its odds, E[R], Kelly, or the Trade plan's numbers without opening the panel.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/trade-plan` (and the drawing, the settings and the symbol's tick).

## Inputs
The entry, stop and target come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` override it, and with no drawing they are required. The drawing keeps no holding time or interval: type `--interval` and `--h` (the box's width in bars) as the chart shows them.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it with the symbol, `--interval` and `--h`.
2. Give the table and the lines under it as they are.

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
