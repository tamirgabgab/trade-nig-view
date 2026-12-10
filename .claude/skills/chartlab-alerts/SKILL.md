---
name: chartlab-alerts
description: "ChartLab's alerts (G8, DT7): list them with what fired, or add, pause, resume or delete one. Writes only after the user's yes."
argument-hint: "list [--limit 10] | add --body JSON | pause ID | resume ID | delete ID"
disable-model-invocation: true
---
# /chartlab-alerts

## When to use
The user asks what alerts they have, what fired, or to add, pause, resume or delete one.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/alerts`; writes `POST /api/alerts`, `PUT /api/alerts/{id}`, `DELETE /api/alerts/{id}`.

## Inputs
Ids come from `list`.

What it sends from the saved Settings, as the screen does: a `rearm` alert without its own `rearm_pct` takes Settings › Day trading › Alerts' rearm %, as the alert form.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. `list` reads only.
2. For `add`, build the alert as JSON by the OpenAPI schema's `AlertIn` (symbol, title, trigger, rule) and show it.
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
