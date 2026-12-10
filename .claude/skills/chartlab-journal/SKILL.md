---
name: chartlab-journal
description: "ChartLab's decision journal (DT13): list the decisions with their outcomes and the calibration of the user's confidence beside DT11's, or record a decision, append a note, or void one. Append-only; writes only after the user's yes."
argument-hint: "list [--limit 20] | record SYMBOL --interval 5m --h 12 --entered|--skipped --confidence 1-99 [--with-odds] [--note T] | note ID --text T | void ID --text REASON"
disable-model-invocation: true
---
# /chartlab-journal

## When to use
The user asks how their decisions turned out, how calibrated their confidence is, or to record a decision, a note or a void.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/journal`; writes `POST /api/journal`, `POST /api/journal/{id}/note`, `POST /api/journal/{id}/void` (and `POST /api/odds` with `--with-odds`).

## Inputs
`record` reads the drawing as the other plan skills do. What it sends from the saved Settings, as the screen does: the Size & check request (Sizing and Pre-trade check, with the drawing's span), Session clock's flat-by on intraday bars (`--flat-by` overrides it), the History tab's setup, and with `--with-odds` the Odds tab's request; `list` sends Settings › Day trading › Journal's bins and minimums and Setup history's confidence. A recorded decision never changes: a mistake is voided with its reason and stays visible.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. `list` reads only.
2. `record` needs the user's own probability (`--confidence`, a whole percent from 1 to 99): ask for it, never suggest one.
3. Run a write without `--yes`, show the request, and send it with `--yes` after the user's yes.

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
