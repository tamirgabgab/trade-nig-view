# ADR 0154 — Alerts on drawings: the line as the chart draws it, following the drawing (LP5)

- Status: Accepted (2026-12-12)
- Round: LP5 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-12, before LP5)". Builds on ADR 0082
  (alerts, G8), ADR 0127 (rearm, dated alerts, DT7) and the drawings' document (ARCHITECTURE §5.2).

## Context
A price level is one number; a trend line, a channel or a rectangle is not, and the user draws them on the chart.
The drawings are stored on the backend (`app/storage/drawings.py`) with their anchors in data space (a bar's open
time and a price), so the alerts' thread can read them. Two questions decide every number: where the line is at a
given moment, and what happens to the alert when the drawing moves or goes.

## Decision
- **The line is the chart's line** (answers 3 and 4). `ChartEngine` places an anchor at a fractional bar index
  (`frontend/src/drawings/anchors.ts`, `timeToLogical`) and draws a straight line in pixels, whose y is affine in the
  price (normal and percent scales) or in its log (log scale). So the alert's line is straight in bar index, on the
  bars of the interval (and extended hours) of the chart it was made on, and in price or log price as that chart
  was; the three are stored on the alert's rule (`interval`, `extended`, `log`) and the drawings' model is unchanged.
  A night or a weekend is one bar step, as on screen. `app.analysis.drawing_line` ports `timeToLogical` (pure, numpy,
  formulas in its docstring) and is checked against a scalar golden model of the TypeScript on every bar
  (`rtol=1e-9`, `atol=1e-12`); `frontend/src/drawings/alertLine.ts` repeats it only to show where the line is in the
  form.
- **Now is a bar.** A live price is compared with the line at the bar `now` falls in: the last bar opened by now,
  or the next index once that bar's span has ended (`bar_of`). Extrapolating wall-clock time past the last cached
  bar would put a Monday morning three bars on; the chart shows the new bar one step on. At bar close (answer 2):
  each closed bar's close (`last_closed`) against the line at that bar.
- **The kinds** (answers 1, 6, 7, 8): `horizontal_line` and `extended_line` everywhere; `horizontal_ray` and `ray`
  from their first anchor on (a ray drawn right to left never reaches a new bar: refused); `trend_line` between its
  anchors; a `parallel_channel`'s upper or lower edge (the line AB, and its parallel through C shifted by
  `d = y_C − y_AB(x_C)`, upper by the sign of `d`), drawn as segments so watched between A and B; a `rectangle` as a
  zone between its prices and its times, with sides `inside` and `outside` and the directions entering, exiting or
  either. Two anchors on one bar have no slope: refused. Before its span the alert waits ("Starts on …"); past it
  the alert is paused and `expired` with the end's date. `rearm` is for lines, the distance taken from the line's
  level at the bar.
- **The alert follows the drawing.** It reads the drawing at each check, keeping only a digest of the anchors it
  armed on (`rule.seen`), never a copy of the level. A changed digest arms it afresh without firing: a drag across
  the price is not a crossing, while a line whose slope carries it through a still price is. `PUT /api/drawings`
  calls `AlertService.follow(symbol)`, so a move, a deletion or a return is seen at once, not at the next check.
- **Deleting a drawing** (answers 5, 9, 10): every removal path (the floating toolbar, Del and the eraser, the
  settings panel, the Object tree, Remove all drawings) goes through one helper, which asks under every Confirm
  setting when the drawing has alerts: delete both (Undo puts the drawing back, saves it, then posts the alerts
  again), the drawing only (the server pauses the alert with `GONE`, and resumes it when a save brings the drawing
  back: Undo), or cancel. An alert paused by the user stays paused when its drawing returns. The drawings' save is
  debounced, so the form and the Undo flush it first (`flushDrawingSave`).
- **The menu** (answer 11): a right click on a drawing selects it (the left click's hit test), and the chart's menu
  starts with "Add alert on <drawing>"; the floating toolbar has Add alert. The form opens on the drawing, and the
  title names it ("Trend line, AAPL 1D: crossing up").
- **No number of an existing alert changes.** Every drawing state lives in the fields `Alert` already had (`side`,
  `checked`, `note`, `expired`, `disarmed`) or in the new rule, so an old alert's `GET /api/alerts` is byte-identical:
  a test compares one alert of every earlier kind, its state and a firing with a snapshot written on the commit
  before LP5 (`tests/fixtures/lp5_alerts_before.json`).

## Consequences
- A drawing's bars are read at most every 15 s per symbol, interval and hours (`LINE_BARS_S`): a live alert is
  checked up to once a second.
- The server places anchors on the interval's bars from a week before the drawing's first anchor (a window that
  never slides past an anchor, whose index would then move by itself and ring a crossing nobody made). The chart
  extrapolates an anchor before the bars it loaded with their spacing; where the chart has fewer bars than the
  server, the line can differ slightly from the screen's.
- A server pause has a note (the drawing gone, a shape it cannot follow, an end passed); a save that brings the
  drawing back or moves it resumes such an alert, never one the user paused (no note). A paused alert put back by
  an Undo after its line ended is kept expired rather than refused. A failing check never fails the drawings' save.
- A line drawn on a log chart stays straight in log price for its alert even if the chart goes back to linear; a
  new alert takes the scale of the chart at that moment.
- A notice for a missing symbol or bars stays on the alert ("Not checked: …"), which keeps trying.
