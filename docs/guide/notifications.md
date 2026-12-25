# Notifications and watchers

This chapter walks Phase NT's tools in the order you use them, from a message on your phone to a condition the
research agent proposes. Each step is described where it lives on the screen; this chapter only puts them in order
and links to them. The [Notifications and watchers](learn:notifications) learn page gives the same path with the math
of each step.

Paper only: ChartLab sends no order anywhere, and a message is a condition met, not a recommendation.

## The path

1. **Set up Telegram.** Run `.\scripts\telegram-setup.ps1`: paste the bot's token from BotFather into Notepad, then
   send the bot a message; the script finds your chat and sends a test. The token and the chat id live only in `.env`.
   Then Settings › [Notifications](learn:guide-settings#notifications): the quiet hours, the daily limit and which
   kinds of alert ring Telegram. Messages go only while the backend runs; Settings ›
   [Agents](learn:guide-settings#agents)' **Background always** keeps one running.
2. **Make a watcher.** The Alerts tab › Watchers › [Create watcher](learn:guide-chart#watchers): rows on
   indicators, fields and [expressions](learn:guide-chart#expressions), or a strategy, on one symbol, a watchlist or
   a universe. It is checked on every closed bar and fires when its rule becomes true.
3. **Watch the board.** The [watch board](learn:guide-chart#the-watch-board) (`Alt+Shift+8`) shows every watched
   symbol: how close it is to firing, its conditions, the feed and Telegram's state. **Pause** stops one symbol;
   **Mute** holds every Telegram message of that row, its follow-up's check-ins and exit included, while the firing is
   still logged and its follow-up still runs.
4. **Follow it up.** Every firing opens a paper trade; Telegram gets its check-ins and its exit, and the Alerts tab ›
   [Follow-ups](learn:guide-chart#follow-ups) shows each trade and each watcher's record against buy-and-hold and a
   random entry.
5. **Study it first.** Sectors › [Events](learn:guide-research#events) answers "what happened after X?" on a set of
   symbols, after costs and against any bar, with a q over the whole run. **Watch this** turns the condition into a
   watcher whose follow-up trades as the study did.
6. **Let the agent search.** Agents › [Research agent](learn:guide-agents#research-agent) searches a closed space of conditions,
   tests the finalists on a holdout it never read, and proposes the few that pass every gate. **Approve** makes a
   watcher; its live record is compared with the holdout's interval and flagged when it falls out of it.

## What counts toward the daily limit

The alerts' firings, the follow-ups' check-ins and exits, and the agent's nightly message count toward **Messages a
day**. ChartLab's own notices (back after a gap, the daily "alive" message, the limit reached) do not. A muted row
sends nothing, so it counts nothing. When something does not arrive, see
[Notifications do not appear](learn:guide-troubleshooting#notifications-do-not-appear).
