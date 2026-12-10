---
name: chartlab-why
description: "ChartLab's 'why' cards (DT12): each source's share of the log-odds, the threshold and what would change the decision; each limit's arithmetic, the stop where another limit binds and every rule's margin. Use when the user asks why the odds or the size are what they are."
argument-hint: "SYMBOL --interval 1D --h 10 [--entry P --stop P --target P --time T]"
---
# /chartlab-why

## When to use
The user asks why a plan's probability or size is what it is, or what would have to change.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/odds` and `POST /api/trade-plan/size`, their `explain` (and the drawing, the settings and the tick).

## Inputs
The entry, stop and target come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` override it, and with no drawing they are required. The drawing keeps no holding time or interval: type `--interval` and `--h` (the box's width in bars) as the chart shows them.

What it sends from the saved Settings, as the screen does: the Odds tab's request (as `/chartlab-odds`), then the Size & check tab's (Sizing and Pre-trade check) with the drawing's span for the earnings check and this Odds Run's probability.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Explain from the tables only; every number is the computation's, none is yours.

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
