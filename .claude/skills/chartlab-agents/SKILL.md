---
name: chartlab-agents
description: "ChartLab's paper agents, read only: each paper account's equity and what the trading and the dollar's move made, and a profile's board of tickets. Use when the user asks how the paper agents are doing."
argument-hint: "[day|swing|position|long_term]"
---
# /chartlab-agents

## When to use
The user asks about the paper agents, their accounts or today's tickets.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/accounts`, `GET /api/recommendations/{profile}` (and the settings and the ticks).

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it (one profile, or all four).
2. Give the accounts, then the boards.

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
- Never runs, pauses, resumes, retires or updates an agent or an account.
