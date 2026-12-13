# ADR 0161 — Telegram: one outbox, one client, each kind's channels (NT1)

- Status: Accepted (2026-12-13)
- Round: NT1 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-13, before NT1)". Builds on ADR 0127
  (the clock's alerts), ADR 0141 (keys and privacy), ADR 0134 (the background task's hours) and ADR 0154 (alerts on
  drawings).

## Context
Alerts rang only in an open page: a toast, a sound and a browser notification while the tab was hidden. The user
wants them on the phone, through Telegram, also while ChartLab is closed. The Bot API takes the token in the URL
path (`https://api.telegram.org/bot<token>/sendMessage`), so every HTTP log line and error that names the URL
would carry it; an alert that rings while the network is down must not be lost, nor sent twice after a restart.

## Decision
- **One client, three methods.** `app/notify/telegram.py` is the only code that names `api.telegram.org`, and
  calls only `getMe`, `sendMessage` (plain text, no link preview, cut under Telegram's 4,096 characters) and
  `getUpdates`, the last only from the setup command (`python -m app.notify.telegram setup`, run by
  `scripts/telegram-setup.ps1` / `.sh`). `tests/unit/test_telegram_safety.py` fails on another host spelling, on
  any other Bot API method in the code or the scripts, and (by AST) on a `_call` or `setup_updates` use outside
  them. httpx2, no new dependency; the token bucket and circuit breaker of `app/data/ratelimit.py`.
- **The secrets.** The token and the chat id live only in `.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
  `SecretStr`). `guard_logs()` puts a redacting filter on the HTTP loggers (httpx2 logs the URL at INFO), every
  error is built inside the `except` and raised outside it (no `__context__` holding the URL), and `redact()`
  replaces both secrets and any token-shaped text. `GET /api/notify` says only whether they are set; Keys & privacy
  lists the bot and the host. Tests check each error, each log line at DEBUG and the status for both secrets.
- **The outbox (`notify_outbox` in `app.db`).** One row per firing, keyed `alert:<seq>` (the alerts' sequence is
  never reused, a cleared log keeps it); `INSERT OR IGNORE` and the last handed sequence (`notify_meta`) are
  written in one transaction, and at start `reconcile` queues what the alerts saved after the last handover
  (marked late), so a crash between the two loses nothing and repeats nothing. Rows of one check share a batch and
  go as **one message per check** (answer 12), in order. A row is retried with backoff until it is **stale**
  (6 h by default, quiet hours not counted, answer 10), then kept and counted.
- **An unknown outcome is never resent.** A request that may have reached Telegram (a read timeout after the
  connection) marks its rows **unconfirmed**: a message may be lost, never doubled. A refusal for the message
  itself (400) marks them **failed**; a revoked token or a blocked bot holds the queue for 15 minutes and shows the
  reason; a 429 waits Telegram's `retry_after`; a network failure opens the breaker with jittered backoff.
- **Settings › Notifications** (`AppSettings.notifications`): Telegram on (it also needs `.env`), each kind's
  channels (app, sound, browser, Telegram; all on, answer 11), quiet hours 00:00 to 07:00 with one summary at
  their end or drop (answer 8), a daily cap of 50 with one notice (answer 9), the stale age, a "back up after a
  gap" message (the backend's heartbeat sees a gap whether it was closed or the computer slept) and a daily
  "alive" message (answer 7). The frontend's toast, sound and browser notification follow the same channels; each
  firing carries its alert's kind (`Fired.kind`; Alert my plan's three are `plan`). An alert has its own Telegram
  switch (`AlertIn.telegram`, null: its kind's), which the form starts from the kind's channel.
- **OFFLINE=1 never sends**: no client is made, and the state says so.
- **The background task around the clock (answers 5 and 6).** `Agents.background_always` (on) lives in
  Settings › Agents, where the task's hours already were; Notifications points to it. `app.agent.hours` prints
  `HH:00 N`, after `always` when on; `install-agents.ps1` registers an at-sign-in trigger plus one repeating every 15 minutes
  without end and no time limit, and `agents-background.ps1 -Always` watches with no window. One task serves the
  paper accounts and the alerts.
- **The messages are English** (answer 3), plain text, the price through `app.display.fmt`, with the footer
  "Condition met, not a recommendation; paper only."

## Consequences
- Messages go only while a backend runs (the app open, or the background task); the guide says so.
- The recorded answers (`tests/fixtures/telegram_answers.json`) are written to the Bot API's documented shapes by
  hand: this environment cannot reach `api.telegram.org`. They include a 429 with `retry_after`, a revoked token
  (401), a blocked bot (403), a missing chat, a too-long message, a 502 and `getUpdates` with a private chat, a
  group and two people.
- No current alert carries money, so the "money amounts" switch (answer 4: on by default) comes with NT4's
  follow-up messages, the first to carry them.
- `AlertIn.plan` marks Alert my plan's three, so an undone delete keeps their channels. A request that ran
  into the shutdown is given 20 s: the thread closes the outbox after its turn, so a message being sent is
  still marked sent. "Exchange" as the dates' zone reads as UTC here (no symbol), as the Claude meter.
- Stale age counts only the time outside quiet hours; `getUpdates` in the setup confirms what it read
  (`offset`), so its long poll waits.
