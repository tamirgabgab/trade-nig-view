# ADR 0188 — The notification centre

- Status: Accepted (2026-12-18)
- Round: UT4 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-18, before UT4)". No number of a
  computation moved. `app.db` goes to schema version 5 (AB3, ADR 0176).

## Context
What happened while the user looked elsewhere was spread out: a toast that lasts seconds, the Alerts tab's log, the
follow-ups' tab, Agents' notes, a backup warning in Settings, and Telegram for the kinds and hours its channels
allow. Nothing kept one list of it, and a toast closed meant it was gone.

## Decisions
- **What is kept** (the user's answer: events and important toasts): the backend writes the alerts and watchers
  that fired (`alert:{seq}`), the follow-ups' check-ins and exits (`follow:{outbox key}`), the paper accounts' notes
  (`note:{seq}`) and a failed backup; the page writes its failures (a new `uiStore.showError`, which about twenty
  "Could not …" toasts now use) and every toast with Undo or Show. Plain toasts ("Copied", "Saved as my default")
  are not kept. Planner jobs the backend runs are not written: their end reaches the page as a Show toast.
- **Where** (the user's answer): a table `inbox` in `app.db` (`app.storage.inbox`: id, unique `key`, created, kind,
  title, body, `link` as JSON, read), migration 4 → 5 with the fixture `app-v5.db`. A message with a key is written
  once (`ON CONFLICT(key) DO NOTHING`), so a firing replayed after a restart is not doubled.
- **How long** (the user's answer): Settings › Notifications › Keep notifications (days), `inbox_days`, 30 (1 to
  365); older messages are deleted at every write and every read, so a shorter setting applies at once.
- **Channels do not gate it** (the user's answer): the centre is written beside the Telegram outbox, never in its
  place, and a muted Watch board row's follow-up lines are kept too (`FollowUpService`'s new `kept` callback gets
  every line; `send` still gets only the unmuted ones). A failed backup is kept once a day per error text (the
  backend retries every hour). Writing never fails the caller (`inbox_feed.keep` logs).
- **The API:** `GET /api/inbox` (the newest 200 and the unread count of all), `POST /api/inbox` (kind `app` only:
  the page cannot write a backend kind), `POST /api/inbox/read` (ids, or null for all), `DELETE /api/inbox`. The
  kind filter is the page's, on the 200 it has.
- **The bell** (`InboxButton`) sits in the top bar on every view, with the unread count (99+). Its popover is
  non-modal like UX8's InfoPopover (both now use `usePopoverDismiss`): Show (a kind), Mark all read, Clear all
  (asks first under Settings › General › Confirm's bulk rule), and the messages with their kind, symbol, time
  (`EventTime`) and an unread dot. Opening it marks nothing; a click marks one read and follows its `link`: a symbol
  opens its chart, a side panel tab opens that tab, a view switches to it, a Settings section opens the dialog there
  (`uiStore.openSettingsSection`). A kept toast links to the view it was shown on; Undo itself stays in the toast.
- **Two windows** agree by polling every 10 s and on focus; no push channel.
- **Room for the bell:** the top bar keeps its width by moving Show keyboard shortcuts into More under 1,440 px
  (it was 1,280 px), and Compare, Replay and the layout's name under 1,000 px (it was 960 px).
- **A reload is not a failure:** toasts raised while the page unloads (a fetch the reload cut off) are not kept.

## Consequences
- The page keeps a toast through `keepToasts`, set once in `main.tsx`; unit tests set none, so no test sends it.
- Telegram's outbox and its tests are unchanged; the centre adds one row per event to `app.db`.
- Not done: a "sent to Telegram" mark on a message, push between windows, and Undo from the centre.
