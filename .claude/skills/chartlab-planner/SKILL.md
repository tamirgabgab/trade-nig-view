---
name: chartlab-planner
description: "A ChartLab Planner run from the user's words: a Market plan, a Withdraw plan or the Equity tab's plan, with its totals and warnings. Use when the user asks what a savings, withdrawal or employer-equity plan would have given."
argument-hint: "market|withdraw|equity-plan --body JSON"
---
# /chartlab-planner

## When to use
The user describes a plan (deposits, a withdrawal rule, ESPP or RSU) and asks what it gives.

## What it reads
The running ChartLab app's own API on this machine: `POST /api/planner/market`, `POST /api/planner/withdraw`, `POST /api/planner/equity-plan` (and the settings).

## Inputs
Nothing is saved: the Planner's own forms are not changed.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Build the request from the user's words by the OpenAPI schema (`MarketRequest`, `WithdrawRequest`, `EquityPlanRequest`); ask for what is missing rather than invent it.
2. Show the request, run it, and give the totals and every warning.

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
