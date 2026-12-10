---
name: chartlab-alert-plan
description: "ChartLab's 'Alert my plan' (DT7): three alerts from a Trade plan drawing in one go, the stop, the target and flat by, on the plan's day. Writes only after the user's yes."
argument-hint: "SYMBOL [--entry P --stop P --target P --time T] [--flat-by-time HH:MM] [--lead-min N]"
disable-model-invocation: true
---
# /chartlab-alert-plan

## When to use
The user asks to be alerted at a plan's stop, target and flat-by time.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/alerts/plan` (and the drawing, the settings and the tick).

## Inputs
An intraday Trade plan drawing (its entry's time in UTC seconds); typed prices override it.

What it sends from the saved Settings, as the screen does: Settings › Day trading › Session clock's flat-by and Alerts' lead, as the "Alert my plan" button; `--flat-by-time` and `--lead-min` override them.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it without `--yes` and show the request.
2. After the user's yes, run it again with `--yes` and give the three alerts.

## Writing (this skill writes)
- Run it first without `--yes`: nothing is sent, and it prints the exact request.
- Show the user that request and ask in one line. Run again with `--yes` only after they say yes.
- One yes covers one request.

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
