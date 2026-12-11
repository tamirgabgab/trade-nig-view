---
name: chartlab-size
description: "ChartLab's position size (DT4): whole units as the smallest of the limits, the limit that decided, the fresh price it is sized at and the evidence ladder. Use when the user asks how many shares a planned trade allows."
argument-hint: "SYMBOL [--entry P --stop P --target P --time T] [--resting] [--account ID]"
---
# /chartlab-size

## When to use
The user asks how big a planned trade may be under their limits.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/trade-plan/size` (and the drawing, the settings and the tick).

## Inputs
The entry, stop, target and entry time come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` (the entry's bar: UTC seconds, or YYYY-MM-DD) override it. With no drawing, type all four. `--resting` for a resting order, `--account ID` for a paper account other than Settings' one.

What it sends from the saved Settings, as the screen does: Settings › Day trading › Sizing and Pre-trade check, as the Size & check tab sends them before a History Run.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the units, the binding limit and the limits' table.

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
