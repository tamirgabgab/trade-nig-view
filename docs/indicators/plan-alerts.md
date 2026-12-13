# Alerts of the plan and the clock

DT7 adds to [the alerts](learn:guide-chart#alerts) the kinds a day trader's plan needs. Every alert is checked on
this computer while ChartLab runs, sends nothing outside it and places no order.

## The kinds

- **Time of day:** HH:MM on the exchange's clock (New York; UTC for a coin), on its trading days only: no ring on
  a weekend or a holiday.
- **Early close:** with **Before the close**, a time after the early close keeps its distance to the close: 15:55
  rings at 12:55 on a 13:00 close, $t' = C_{\text{early}} - (16{:}00 - t)$. Without it, a time between the early and the regular close
  rings at the close, and an earlier time stays.
- **Opening bell:** a NYSE session's open, plus some minutes.
- **% move:** the price $p$ against the last daily close before today $C_{-1}$ (unadjusted):
  $100\,(p / C_{-1} - 1) \ge m$ (up), $\le -m$ (down), or either. At most once a day.
- **ORB trigger:** [the scan's](learn:orb-scan) trigger, on today's closed 5m bars (or the next session's, when it
  is set on a weekend, a holiday or after the close), once.
- **Re-arm** (a price alert): after it fires it waits until the price is back across the level by $d$ % (0.2 %):
  for a crossing up of level $K$, until $p \le K - |K| \, d/100$; then the next crossing fires again. A price hovering on
  the level rings once. The distance is a share of the level, so a spread's level of exactly 0 has none: it re-arms
  as soon as the price is back across zero.

## History never fires

An alert takes its state when it is created or resumed. One whose condition already holds then (a time already
past, a move already made, a price already beyond its level, an ORB that already triggered) stays silent that day,
and says so. A time missed while ChartLab was closed rings when it starts, marked late with its own time, on the
same trading day only.

## A date

A dated alert is watched on that exchange date only. Before it, a price alert follows the price without firing;
after it, the alert is paused and marked expired, and deleted 7 days later.

## Alert my plan

The Trade plan's **Alert my plan** sets three dated alerts in one go: the stop and the target (crossing down and
up for a long, the reverse for a short) and flat-by, 5 minutes before the session's flat-by (its close, early
closes too, or your time). They are dated to the entry's trading day, or to today's or the next one when that day
has passed. All three or none: there are at most 100 alerts, and the message says how many to delete.

## Limits

A price alert reads the live trade of a streamed US stock; past the stream's 30 symbols its price is read every
15 seconds, and the Alerts tab says which. A move across a level and back between two reads is missed.
Alerts are checked while ChartLab runs: a time alert missed while it was closed rings late the same trading day
only, never from an earlier day. An alert says the price crossed; it places no order, and a stop alert is not a
stop. Not investment advice. Paper only.
