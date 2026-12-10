---
name: chartlab-history
description: "ChartLab's setup history (DT1): every past firing of a setup played through the drawing's exits and costs, the hit rate against the net break-even with its widened Wilson interval, the verdict and the random bar. Use when the user asks whether a setup beat chance after costs."
argument-hint: "SYMBOL --interval 5m --h 12 --setup orb|level|strategy [--level P | --strategy NAME [--python]]"
---
# /chartlab-history

## When to use
The user asks whether an ORB, a level cross or a strategy's entries have beaten a random bar after costs on a symbol.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/setup-history` (and the drawing, the settings and the tick).

## Inputs
The entry, stop and target come from the symbol's last visible Trade plan drawing (read only); `--entry`, `--stop`, `--target` and `--time` override it, and with no drawing they are required. The drawing keeps no holding time or interval: type `--interval` and `--h` (the box's width in bars) as the chart shows them. `--setup orb` takes `--minutes` (default: the History tab's form, 15 unless a "my default" is saved); `level` takes `--level`; `strategy` takes `--strategy` (`--python` for a file in `strategies/`).

What it sends from the saved Settings, as the screen does: the History tab's costs and spread (its saved "my default", else the app's), Settings › Day trading › Setup history's knobs, Session clock's flat-by on intraday bars, Exit rules' percentiles and Storage's history limit, as the History tab sends them; `--cost-pct`, `--slippage-bps` and `--flat-by` override them.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it with the setup.
2. Give the table, the lift and the trial line.
3. Say that the Run was counted among the symbol's trials (the interval widens with them).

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
