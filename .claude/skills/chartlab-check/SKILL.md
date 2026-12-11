---
name: chartlab-check
description: "ChartLab's pre-trade check (DT5): PASS or BLOCK with each reason and its fix, the loss at the stop, the day's risk at the stops and the correlated entries. Use before a planned trade, when the user asks whether it breaks a limit."
argument-hint: "SYMBOL [--entry P --stop P --target P --time T] [--interval 5m --h N] [--resting] [--account ID]"
---
# /chartlab-check

## When to use
The user asks whether a planned trade passes their limits (max loss, reward:risk, the day's risk, trades a day, the entry window, a duplicate, a stale price).

## What it reads
The running ChartLab app's own API on this machine: `POST /api/trade-plan/size`, its `check` (and the drawing, the settings and the tick).

## Inputs
The entry, stop, target and entry time come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` (the entry's bar: UTC seconds, or YYYY-MM-DD) override it. With no drawing, type all four. `--interval` and `--h` (the trade's bars and its width in bars, together) send the trade's span, as the Size & check tab does, for the warning of an earnings report inside the trade (DT8); without them the earnings are not checked, and the script says so. `--resting` for a resting order, `--account ID` for a paper account other than Settings' one.

What it sends from the saved Settings, as the screen does: Settings › Day trading › Sizing and Pre-trade check, as the Size & check tab sends them before a History Run.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give PASS or BLOCK first, then each reason with its fix (and say when the earnings were not checked).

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
