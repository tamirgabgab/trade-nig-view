# ADR 0171 — The close of Phase NT: learn pages, a linking guide chapter, the review, and Mute silences a row

- Status: Accepted (2026-12-15)
- Round: NT8 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-14, before NT8)", with two more asked
  during the review. Builds on ADR 0162 and 0165 to 0170 (NT1 to NT7) and ADR 0164 (LP11's close, the template).

## Context
Phase NT built seven rounds that hand work to each other: a watcher fires, the Telegram outbox sends, the follow-up
plays a paper trade, the board shows the row, the event study and the agent make watchers. Each round had its own
high code review, so what was left unread were the joins. The phase also had no learn pages of its own beyond
NT3's expression stub, and its guide sections were spread over three chapters.

## Decision
- **Learn pages in LP's template.** `watchers`, `follow-up`, `event-study` and `research-agent`, and `expression.md`
  rewritten to the same sections with the whole language (precedence, parameters, Kleene's three-valued logic, the
  look-back, what is refused), all in `test_learn_pages`' new `NT_PAGES`. An index page, `notifications`, walks the
  seven steps (as `quant` and `day-trading`). Every number in a worked example is computed by the app's own
  functions in `tests/unit/test_nt_learn_examples.py`.
- **A guide chapter that links.** `docs/guide/notifications.md` (`guide-notifications`) puts the flow in order and
  links to the sections where the controls are; nothing moved, so no anchor, learn link or `controls.json` entry
  changed.
- **The review** (`docs/NT_REVIEW.md`, QB_REVIEW's format): one reader on the joins and a fixed matrix
  (concurrency, restart and storage, deletion, switches off, digits, plurals, the guide). Findings fixed with a
  test that failed first: two concurrent Approves made two watchers (one decision at a time now); "1 new proposals"
  and the like (a backend `plural`, the frontend's twin); the digits test never opened the NT screens, and the
  event study's p and q were outside `data-digits`.
- **Mute silences the row** (the user's answer during the review). A board row muted in NT6 held only its firings;
  its follow-up's check-ins and exit still went to Telegram. Now the alerts' thread hands the muted
  (alert, symbol) rows to the follow-ups' step, which marks their lines said without sending them: the trade still
  runs and shows in Follow-ups, and unmuting sends no backlog.
- **NT5's snapshot at `rtol=1e-12`** (approved by the user): sums whose last bit moves between runs, as LP7's.
- **One demo track** in the order of the flow (steps 1111 to 1152); each round's list moved as it was to
  `docs/history/handoff-log.md`.

## Consequences
- No finding moved a pinned number other than NT5's tolerance, so there is no NT9.
- The ResourceWarnings of the backend's tests (about 270 `unclosed database`, most from before NT) are deferred:
  they change no number and no behaviour, and the app closes every store at shutdown.
- The NT screens still have no learn links of their own; the pages are reached from the learn list and the guide
  chapter. Adding links would add controls, so it was left out of the close.
