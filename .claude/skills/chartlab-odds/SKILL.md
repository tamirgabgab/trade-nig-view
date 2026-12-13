---
name: chartlab-odds
description: "ChartLab's calibrated probability (DT11): one P(target before stop) from the stacked sources, whether it beats the constant base rate out of sample, each source's status and the conformal ranges. Use when the user asks for the odds of a plan with their honesty."
argument-hint: "SYMBOL --interval 1D --h 10 [--entry P --stop P --target P --time T] [--meta-model NAME]"
---
# /chartlab-odds

## When to use
The user asks how likely a plan's target is before its stop, and whether that number is better than the base rate.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/odds` (and the drawing, the settings and the tick).

## Inputs
The entry, stop and target come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` override it, and with no drawing they are required. The drawing keeps no holding time or interval: type `--interval` and `--h` (the box's width in bars) as the chart shows them.

What it sends from the saved Settings, as the screen does: the History tab's setup (its saved "my default", else an opening range of 15 minutes; on daily bars a level at the entry), Settings › Day trading › Probabilities and What would change it, Settings › Quant (the residual source's window and band, the FDR), Session clock's flat-by on intraday bars and Storage's history limit, as the Odds tab sends them.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the probability with its 'beats the constant' line first; if it does not beat the constant, say it is the base rate, not an edge.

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
