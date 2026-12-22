# ADR 0231 — The open page's chip, Today's quiet blocks folded, and the pages' empty states

- Status: Accepted (2026-12-22)
- Round: ER4 (`docs/DESIGN_PLAN.md`, Phase ER; ER-F4, ER-F6, Q4); extends ADR 0192 (Today and the rail's pages) and
  G0's empty states (UX3). No settings, no API, no new dependency.

## Context
The rail's five pages (Today, Calendar, Screener, Watch board, Portfolio) open over the chart, and the top bar said
nothing about which one was open: the view switch shows the five views only (ER-F4). Today gave every block the same
weight, the empty ones too, so what was new drowned among "Nothing new." cards (ER-F6). And a page with nothing yet
(no watcher, no account) showed its empty state at the top of a blank page.

## Decision
- **A chip after the view switch** (the user's layout B), only while a rail page is open: a bordered button with the
  page's icon and name, and a menu of the five pages (radios, the open one ticked). The pages stay out of the switch,
  whose bar already needs 1606 px in full (Q4, ADR 0192). The chip shows its icon and name at every width (the user's
  answer): on a page the bar has room, and the name is what answers "where am I" at a glance.
- **No pressed state in the rail** (the user's answer, against the plan's first line): a page lies over the chart's
  region and the rail with it, which is inert under it, so a pressed button there could not be seen. The chip does the
  job.
- **Today** (the user's layout A): the blocks with something new first, in their fixed order; the rest folded into
  one line after them, "Nothing new in:" and their names, each a button that opens the block's place, as the card's
  Open button did. A day with nothing new anywhere keeps its one empty state.
- **The pages' empty states** (G0's 5A), on Watch board and Portfolio (the user's answer: the two whose empty state is
  a first step): `PageEmpty` centres the shared `EmptyState` in the free area under a still sketch of four rows, fading
  out. The sketch is `aria-hidden`, does not pulse and has no `role=status`, so it never reads as a loader (unlike
  `Skeleton`). `EmptyState` itself, used by about twelve panels, is unchanged.

## Consequences
- The guide's Views section names the chip, and `controls.json` its menu; the walk opens the chip on Today.
- Today's unit test no longer finds an empty card; it finds the line and follows one of its names.
- Sectors and Markets on real data at 1440 × 900 are a step for the user's eye; a page still half empty is a finding
  for ER7.
