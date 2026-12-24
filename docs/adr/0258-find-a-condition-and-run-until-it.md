# ADR 0258 — Find a condition on the chart, and run a replay until it

- Status: Accepted (2026-12-24)
- Round: WV1 (`docs/WV_PLAN.md`). Builds on ADR [0221](0221-logic-analyzer.md) (a rule read on every bar) and on R7's bar
  replay. No calculated number moves, no `app.db` migration, no new dependency. One new route, `POST /api/occurrences`.

## Context
The Logic analyzer shows where a rule was true on the bars in view. Nothing took the chart to the next time, nor said how
many times there were over twenty years, and a bar replay stopped only by hand. The user's answers before the round: `Ctrl+F` on the
chart alone; one time is the bar where the condition *became* true; a replay both pauses there by itself and has a button that
jumps, and a practice has the pause alone; the firings of the watcher open in the Logic analyzer can be gone through too.

## Decision
**One answer over the whole history, from the lanes' own reading** (`POST /api/occurrences`). It reads the rule exactly as
`/api/lanes` does (`rule_lanes` and `rule_occurrences` share `_read`), steps it with `watch.step`, and returns the bars it
fired on or would have. An expression has no re-arm or cooldown, so these are the bars where it became true. The bar still
forming is left out. `watch.step` stays the only definition of a firing: Find, the lanes and the alerts cannot disagree.

**One condition, one question** (`findStore`, `useFind`). The find bar and the replay's pause read the same answer. The bar the
chart was brought to is kept by its time and with the question it answers, so older bars that load do not move it, and
another symbol, interval or text starts over instead of pointing at a bar of the last answer.

**A replay says nothing of the future.** The answer holds what comes later, so the cut is made once, in `useFind`: `times`
ends at the replay's bar, and the count, the marks, the arrows and the words are made of it alone ("2 of 2 so far", "None so
far"). What comes after is one field, `next`, read only by the pause and by the jump. The jump's button does not say whether there
is one until it is pressed. A test renders the bar and the marks with and without a later occurrence and compares them.

**Play pauses on the bar it steps onto,** never on the one it stands on, or it could not leave it. While the answer is on its
way Play waits, and when there is nothing it could stop at (a mistake in the text, bars that are not loaded) it pauses and
says why, rather than run past the bar it was asked to stop on.

**The bars are tinted** by a second `BackgroundLayer` behind the candles, the current one stronger, in the theme's warning
colour, which is neither a gain nor a loss. The find bar is a row over the charts and not a panel on them, so it covers no
legend and does not move the replay's bar.

- *Not chosen:* marks on the bars themselves (they are the events' and the trades'); going round at the ends (one would not
  notice having passed the newest); the count of a replay's future as "of 55" (it tells); a search over several symbols
  (the Screener's and the Event study's); the condition kept over a reload (a saved expression does that).

## The four small faults
The leaderboard's table scrolls in its own frame below 1,600 px; the net worth's names and numbers stand in one narrow
table; the portfolio's gains are written with their sign (`gainMoney`), as in Today; the two CSV buttons of Sectors › Events
say what each holds.

## Consequences
- The lanes' box no longer hides what leaves its side (`overflow-y: clip`): its buttons' tooltips were cut off, and a hidden
  box can still be scrolled by the browser, which pushed the lanes' names out of view.
- `IconButton`'s "soon" dot is drawn for a feature of a later round only, not for every button with `aria-disabled`.
- **Known limits:** a watcher is found only on its own interval, as in the lanes. On intraday bars the history is what the
  app has loaded for the symbol. The answer is read again once a minute while the chart is live, so a bar that has just
  closed can take a minute to be counted.
