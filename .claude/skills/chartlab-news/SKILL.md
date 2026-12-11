---
name: chartlab-news
description: "ChartLab's news before the trade (DT8): the newest headlines with their tags, which are new since the News tab last showed them, the day's move from the previous close, and the earnings date entered by hand. Use before a trade, when the user asks what is new on a symbol."
argument-hint: "SYMBOL [--interval 1D] [--limit N]"
---
# /chartlab-news

## When to use
The user asks for a symbol's news, whether anything new came out, or whether an earnings date is near.

## What it reads
The running ChartLab app's own API on this machine: `GET /api/news`, `GET /api/earnings/{symbol}` (and the settings).

## Inputs
The symbol; `--interval` and `--limit` as the News tab's (`--limit` defaults to Settings › Day trading › News' bars listed, as the screen sends it). A headline is new as the screen marks it: after the newest one the News tab showed, and within News' days back.

## Steps
```
uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS
```
1. Run it.
2. Give the new headlines first, then the earnings line; an unknown date is not 'none'.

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
- Never marks a headline as seen: the mark stays the screen's.
