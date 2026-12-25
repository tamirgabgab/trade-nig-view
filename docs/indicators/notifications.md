# Notifications and watchers, page by page

Phase NT's tools follow one idea from a question to a message on your phone: "tell me when this condition starts to
hold, and later tell me whether acting on it would have paid". Each step is a tool of its own with its own page; the
guide's [Notifications and watchers](learn:guide-notifications) chapter walks them on the screen in this order.
Every step is paper only: ChartLab sends no order anywhere, and no message says buy or sell.

## The path

| Step | The question | Learn page | On the screen |
|---|---|---|---|
| 1. Telegram | How does a message reach me, when, and how many a day? | — | [Notifications](learn:guide-settings#notifications) |
| 2. A rule | Which condition, on which symbols and bars? | [Expression](learn:expression), [The free screener](learn:screener) | [Expressions](learn:guide-chart#expressions) |
| 3. A watcher | When does the rule become true on a closed bar, and when does it fire again? | [Watchers](learn:watchers) | [Watchers](learn:guide-chart#watchers) |
| 4. The board | How close is every watched symbol to firing, and what does Telegram send? | [Watchers](learn:watchers#how-to-read-it) | [The watch board](learn:guide-chart#the-watch-board) |
| 5. The follow-up | Was the alert right, after costs, against buy-and-hold and a random entry? | [The follow-up](learn:follow-up) | [Follow-ups](learn:guide-chart#follow-ups) |
| 6. The past | What happened after X on these symbols, and is it more than any bar gave? | [The event study](learn:event-study) | [Events](learn:guide-research#events) |
| 7. The search | Among a thousand simple conditions, does one survive a holdout nobody fitted it to? | [The research agent](learn:research-agent) | [Research agent](learn:guide-agents#research-agent) |

Steps 6 and 7 come back to step 3: **Watch this** and **Approve** make a watcher whose follow-up trades as the study
did, and its live record is compared with the study's interval.

## One rule for the evidence

Each step answers a harder question than the one before it, and each one says how sure it can be:

- **A firing** is a fact about one bar: the rule became true at that close. The verdict is three-valued, so a bar
  that cannot be decided (a warm-up, missing data) neither fires nor counts as false.
- **A follow-up record** is a small sample of live trades: under 20 closed trades only the count is shown, and above
  it the mean net carries a bootstrap interval and the winners' share a Wilson interval.
- **An event study** clusters the occurrences by date (one day's news moves many stocks) and counts every p of the
  run in its q, so sweeping more values costs findings.
- **The agent** never lets its search read the holdout, and counts every candidate the holdout has ever judged in its
  q, so rerunning cannot buy a finding. The event study's trials and the agent's are separate families: each counts
  its own looks.

## What every step shares

- **Closed bars only.** Every rule reads bars up to the one it judges; nothing fires on a bar still forming.
- **The same functions.** The indicators, the expressions, the entry at the next open and the costs are the chart's
  and the backtester's, not copies.
- **Costs are a model:** Settings › Backtests' commission and slippage, and half the measured spread a side (or the
  assumed one where none is measured).
- **The past is not a promise.** A study, a record and a proposal describe what happened; a live record outside the
  study's interval is flagged for review.
- **Your keys stay home.** The Telegram token, the Alpaca keys and Claude's key live only in `.env`; Claude receives a
  goal's text, never market data.
