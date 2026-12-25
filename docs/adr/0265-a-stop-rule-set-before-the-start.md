# ADR 0265 — A stop rule set before the start

- Status: Accepted (2026-12-25)
- Round: BT4 (`docs/BT_PLAN.md`). Amends ADR [0095](0095-honest-evaluation.md): the band is read from 60 sessions on.
  No `app.db` migration, no new dependency.

## Context
An account whose record falls below its band got a note, and what to do was decided then, with the loss on the screen. A
rule decided before the first session cannot be argued with afterwards.

## Decision
**When a live account's record is below its expected band, it is paused.** What it had decided at
that close still fills at the next open, as after Pause; from then on it sells and buys nothing. A note says so; the user
resumes it or retires it.

- **From 60 sessions on,** once after each session, on final bars. The band was checked daily, as the app does, on
  block-bootstrapped copies of the out-of-sample records (no holdout):

  | Record | Checked from | Healthy, year 1 | Healthy, 5 years | No edge, 5 years | Loses 5% a year, year 1 |
  |---|---|---|---|---|---|
  | Trend portfolio, Fixed | day 1 | 12.7% | 13.9% | | |
  | Trend portfolio, Fixed | day 60 | 3.1% | 4.6% | 27.8% | 43.6% |
  | Position, two families | day 1 | 11 to 14% | | | |
  | Position, two families | day 60 | 3 to 5% | | | 18 to 25% |

- **On at first in a new account,** and turned off only before it opens. A running account has a button that adds it from that
  day, dated in its journal (a `rule` row). Once set it is not removed.
- **It writes one `pause` row** (`reason` `below_band`), so the status, Resume and the notes are the ones that existed. After a
  Resume it fires again only once the record has been back inside its band.
- **The "below its band" note and the band's state wait for 60 sessions too,** in every account and forward paper agent: the
  same early days made the same false alarms. A shorter record says how many sessions it has.

## Consequences
- The rule catches a bot that loses, not one that merely has no edge: under a third of those are stopped in five years.
- A healthy account is still stopped now and then, about one in thirty in its first year. That is why it pauses and asks, and
  does not retire.
- The measured shares are of copies of the past's returns. A market unlike it moves them.
- Accounts opened before this round have no rule until the button adds it.
