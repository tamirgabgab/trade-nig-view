# The day-trade desk: one trade, step by step

The **Desk** tab (DT14, ADR 0135) walks one trade from the scan to the journal on one screen. It adds no analysis
of its own: every step is a part that already exists, shown with its state and the reason in words, and opened
in place. The numbers are the ones the step's own tab shows; the desk computes none.

Paper only: ChartLab sends no order. The walk ends at **Add to today's entries** and **Record decision**, never at
a broker. A step that matched a rule is not a buy, and a stop is a plan, not a guarantee.

## The steps

One trade at a time: the charted symbol and its Trade plan drawing.

| Step | What it reads | More |
|---|---|---|
| Scan | the ORB scan's row of the symbol | [The ORB scan](learn:orb-scan) |
| News and earnings date | headlines new since you looked, the next report against the trade | [News before the trade](learn:news-before-the-trade) |
| Trigger | the row's state: a 5m bar closed beyond the opening range | [The ORB scan](learn:orb-scan) |
| Exits | the drawing's stop and target against the exit rules | [Trade plan](learn:trade-plan) |
| Setup history and session clock | the History Run of the drawing, the paths from the same time of day | [Setup history](learn:setup-history) |
| Calibrated odds and range | the Odds Run of the drawing and the last bar | [Odds](learn:odds) |
| Size and evidence | the size under every limit and the evidence level | [Sizing a trade](learn:trade-sizing) |
| Pre-trade check | PASS or BLOCK with every reason | [Sizing a trade](learn:trade-sizing) |
| Why card | the odds' and the size's cards | [Why](learn:odds-why) |
| Alerts from the plan | the plan's dated alerts at the drawing's prices | [Alerts of the plan](learn:plan-alerts) |
| Record in the journal | a decision on this drawing | [The decision journal](learn:decision-journal) |

## A step's state

Each state is read from facts that are already kept, never from a click on the desk:

- **Done:** nothing is left to do on it.
- **Waiting:** it needs an action or time: a Run not started, a range still forming, headlines not read.
- **Missing:** an input is not there: no drawing, no earnings date, no bars today, a Run that failed.
- **Blocked:** it says no: the entry window ended, the size is 0, the check is a BLOCK, a Bar Replay.
- **Stale:** it ran on another drawing or an earlier bar.

**Skipped** marks a step that waits or is missing while you acted on a later one (drew the plan, ran a Run,
armed the alerts, recorded a decision); a blocked or stale step is not marked. The order is a guide, not a gate.

## Stale feeds nothing

A result is used by a later step only while it is of the same drawing, by the rules its own tab already keeps:

- The **History Run** is kept by the drawing: the symbol, the entry, the stop and the target. A new bar leaves it
  done, and the step says how many bars ago it ran. Moved, it is stale: the size reads no Kelly from it and the
  evidence is thin again.
- The **Odds Run** is kept by the drawing, its holding time and the chart's last bar. A new bar or a moved
  drawing makes it stale: its probability is not sent to the check, its card is not shown as this drawing's, and
  the journal freezes no probability with a decision. An Odds Run of a drawing whose entry is not the last closed
  bar, by the journal's own rule (the API's `origin_last_closed`), is of then, not now: the step and the Why step
  say so, and the check and Record decision leave its probability out too (ADR 0146, one rule for the three).
- The **alerts** are stale when the plan's dated alerts are at other prices than the drawing's; when one of them
  is paused, has fired or was deleted, the step waits instead.

## The probability in the check

The calibrated probability $p$ of the Odds Run joins the pre-trade check as a warning, never a block. With
$R = |T - E| / |E - S|$ for the entry $E$, the stop $S$ and the target $T$, the break-even probability before
costs is

$$
p^{*} = \frac{1}{1 + R},
$$

and the check warns when $p < p^{*}$. With no fresh Odds Run nothing is sent, and the check is as without it.

| Symbol | Meaning |
|---|---|
| $E$, $S$, $T$ | the drawing's entry, stop and target |
| $R$ | reward to risk |
| $p$ | DT11's calibrated P(target before stop) |
| $p^{*}$ | the probability at which the expected R is 0, before costs |

## Draw the plan

On the Trigger step, **Draw the plan** puts a Trade plan drawing on a 5m chart from the scan's row: the entry at
the last closed 5m bar's close, the stop by the opening-range rule and the target at Settings' R multiple, both
from the exit rules' own answer, and the box to the entry window's end. A plan the rules refuse is not drawn, and
the refusal says why. The drawing is an ordinary one: move it as you like.

## Recording from the desk

The desk records through the same Record decision as Size & check, so a decision it allows is the same record.
It asks for two more things, each a setting (Settings › Day trading › Desk):

- a History Run of this drawing before any decision;
- no **Record as entered** while the check is a BLOCK (**Record as skipped** stays).

In a Bar Replay the desk is read only: the steps show what was known at the cursor, and nothing is recorded or
added to today's entries. The scan is of today, so its steps say so.

## Limits

- **The desk computes nothing of its own.** Every number on it is a tab's or an endpoint's; a step is only as good as
  the tool behind it, and its limits are that tool's ([Setup history](learn:setup-history),
  [Odds](learn:odds), [sizing and the check](learn:trade-sizing)).
- **The state is not kept.** After a reload the History and Odds steps wait for a Run again, as in their tabs.
- **One trade at a time:** the active symbol and its Trade plan drawing.
- **A History Run on 5m bars needs a month of 5m history** in the cache; with less the step shows the reason and
  the fix (`scripts/backfill`).
- **Delayed data.** Alpaca's free SIP bars are 15 minutes late, so a trigger the desk shows may be older than it
  looks; every price shows its age.
- **No hand-off.** The desk ends at Add to today's entries and Record decision: no order is sent anywhere, and no
  paper account is written. Not investment advice.

Where it is on the screen: the guide's [The day-trade desk](learn:guide-desk); the whole path, page by page:
[Day trading](learn:day-trading).
