# ADR 0251 — Price alerts as lines on the chart, changed in place

- Status: Accepted (2026-12-24)
- Round: QW3 (`docs/QW_PLAN.md`). Amends ADR [0082](0082-alerts.md) (the alerts and their service). No
  calculated number moves, no `app.db` migration (one new switch in the settings document), no new dependency.

## Context
A price alert was seen only in the Alerts tab, as text. To move one, the user deleted it and created another, which
lost its history and its follow-ups: the app had no way to change an alert, and neither had the API. The user's answers
before the round: a right click opens the form and creates nothing by itself; editing is reached from the line only;
only active alerts have a line; none in the chart's picture; a trade plan's alert has a line that is not dragged; and an
alert is dragged on the active chart only, as drawings are.

## Decision
**One route changes a price alert in place.** `PATCH /api/alerts/{id}` takes the whole `AlertIn` and keeps the id, the
time it was created, its firings and its follow-ups. It is armed afresh, so the level crossing the price is not the price
crossing the level. It refuses another kind of alert, another symbol, a trade plan's alert (its level is the plan's) and
an alert that is no longer active: one that fired while its line was held, or its form open, is not armed again by the
save.

**What "afresh" means, in the engine.** Two rules of `_price_step` changed, for a resumed alert too:
- The cooldown of an "every time" alert counts only a firing since it was last armed. Before, an alert moved right after
  it fired swallowed the first crossing of its new level.
- Arming never fires, whatever side the alert held.

After hours there is no price to take a side from. The last side is kept where it must still hold (the level did not
move, or moved away from the price), so a gap at the next open fires. Moved toward the price, the side is unknown until
the first regular trade, as for an alert created after hours, and a gap over it is not reported.

**A line is a primitive that also takes the pointer.** `chart/alertLines.ts` draws the lines and their labels on the price
axis, and implements `PaneGrip` (`grips`, `grab`, `move`, `drop`). `DrawingManager`, the one owner of the pointer on the
price pane, offers it a press only where no drawing is, holds the chart's pan meanwhile, and passes Esc, a lost pointer
and **Lock all drawings** to it. A second set of listeners would have raced the drawings and the pan.
- A press that moves under 4 px changes nothing, like a click; the level is rounded to the symbol's tick and stays
  above zero.
- The lines are left out of the price scale's fit, so a far alert does not flatten the candles, and a line off the pane
  writes no label.
- They are hidden while a symbol's own bars are not on the chart and in Bar Replay: an alert is about the price now.

**Shown at once, put back if refused.** The change is written into the alerts the page holds before the server answers,
with the poll in flight cancelled, so the line never jumps back. A refusal restores it and says why.

**Its words follow its level.** The number in the title is replaced when the title names the old level; a name without it
is kept while the level stays, and becomes the app's words once it moves, so a title never names a wrong price.

- *Not chosen:* delete and create (loses the history); an Edit button in the Alerts tab, and a faint line for a paused
  alert (the user's answers); the library's own price lines (no dragging, no bell, and part of the picture).

## Consequences
- Settings › Chart › **Alert lines**, on (`chart.marks.alerts`).
- Something else to drag on the price pane implements `PaneGrip`; it adds no listener of its own.
- `e2e/alert-lines.spec.ts` drags, cancels, undoes, edits, pauses and deletes by the mouse.
