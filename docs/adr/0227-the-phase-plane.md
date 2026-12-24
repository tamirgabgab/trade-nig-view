# ADR 0227 — The phase plane: two numbers of a rule, the region where it is true, and the trail

- Status: Accepted (2026-12-22); amended by ADR 0246
- Round: LK10 (`docs/LK_PLAN.md`), proposal 15. Extends ADR 0166, 0217, 0219 and 0221. No verdict, firing, message, indicator
  or saved rule changes. No new dependency, no `app.db` schema version.

## Context
The Watch board says how far each condition is, and the Logic analyzer which were true on each bar. Neither shows where two
indicators stand together and which way they go: RSI 48 and falling towards 40 while ADX climbs over 20 reads as one move
on a plane, and as two unrelated distances in a table. The user answered four questions, each with the recommendation: a side
panel tab beside the chart; a rule's own numbers and also any two; the region with the other conditions as they are on the
last bar; a trail of 30 bars over the points of a year.

## Decisions
- **The axes are the numbers the rule compares** (`analysis/plane.py`, `POST /api/plane`), in the rule's order. A condition with a
  number on one side gives its other side. Two sides that move give their gap, whose threshold is 0: in % of the second side
  when one is a price or a volume, else the difference. A rule that compares one number is drawn against that number's own
  change over 5 bars, the textbook phase plane.
- **The same number is one axis,** known by its values on every bar and not by its text: `rsi()`, `rsi(14)` and `rsi(14).rsi` are
  one, and so are a form's price and an expression's `close`. Two indicators with one name (an RSI of the close and one of
  the high) are two, and the second is called `RSI 14 RSI (2)`. A number with no value yet is known by its text.
- **The region is a cut through the rule on the last bar, and it is exact for it.** On a grid of values the conditions on the axes
  are worked out again, every other condition stays with its verdict of the last bar, and the rule's own gates join them.
  So the last bar's point is in the region exactly when the rule is true on it (to one step of the grid where an edge is
  slanted), which a test asserts over 115 bars of 12 rules. A bar of last month may be true outside the region, or in it
  and not true, as its other conditions were not today's: the panel says so in words, and each point is filled by its own
  verdict.
- **Nothing that is held is hidden:** the conditions held are listed with their verdicts, and a number that stands beside an axis
  (`close > 0.98 * sma(200)` with the close on an axis) is told with its value. When nothing is shaded, the condition whose
  other verdict alone would open the region is marked **blocks**, the same idea as the board's. A condition that the
  language refuses once its other numbers are fixed (`clip` with its bounds crossed) is held too.
- **What depends on earlier bars is read for this bar.** A cross can be true only from the other side of its threshold, so it has
  a half plane when the bar before was there, and is held otherwise. A Schmitt trigger has the threshold it waits for now.
  `then`, `within` and `held` are held. An undecided verdict is not true, so its cells are not shaded.
- **The region is where the rule is true, not where it fires:** the re-arm, the cooldown and "held for" are the Logic analyzer's.
- **Thresholds are lines of the grid itself,** so an edge that is a number is exact to the last digit. An edge that depends on both
  axes is stepped, 160 steps an axis, finer than the picture's pixels. The cells are joined into rectangles before they are sent.
- **One evaluation:** the values, the verdicts and the gates come from the check's and the board's code. The page only draws. A
  watcher is read on its own bars whatever the chart shows, an expression on the chart's or on its own longer interval.
- **A replay sends the chart's cursor bar** (`at`: its time and its interval) and the server ends at the last bar closed by that bar's
  close, or by now if that is earlier (a replay may stand on the bar still forming). `Age (days)` of a
  past bar is 0, as when it closed (ADR 0246). A daily watcher on an hourly replay knows the day before, never the day in progress.
  Each plane reads the whole history, so the page asks for the next step once the one before is answered. A short tail
  would be faster, and its RSI and ADX would not be the chart's.
- **Any two numbers of the expression language** too, with an optional condition for the region, and four pairs to start from. What the
  tab shows is not kept after a reload, like the Logic analyzer's rule.
- **SVG through `ChartFrame`,** as the pages' charts, not a chart pane: both axes are values and none is time.

## Consequences
- A rule of ten conditions is still seen two numbers at a time. The rest is in the list under the picture.
- A far outlier squeezes the rest of the points: the axes hold every point and every threshold on them.
- Python strategies have no rows, so no plane, as they have no lanes.
- The names given to lanes (ADR 0224) are not shown here.
