# The day-trade desk

The **Desk** tab walks one trade from the scan to the journal on one screen: the charted symbol and its Trade plan
drawing, in the order of a day trade. Every step is a part of ChartLab that already exists; the desk shows its
state, says why, and opens it in place. It computes no number of its own ([learn page](learn:day-trade-desk)).

Paper only: ChartLab sends no order. The walk ends at **Add to today's entries** and **Record decision**.

![The Desk tab with a plan drawn from the scan](img/desk.png)

## Day trading: where to start

The day-trading tools are spread over several tabs; this is the path through them, the desk's order. Each line
names the place on the screen and its guide section; the [Day trading](learn:day-trading) learn page gives the
same path with the math of each step.

1. **Find a symbol:** the sidebar's [Scan](learn:guide-chart#scan) tab, the opening-range breakouts of the open
   watchlist (or the universe), most traded first; the daily setups are built-in strategies of the
   [screener](learn:guide-strategies).
2. **Read the news:** the sidebar's [News](learn:guide-indicators-and-analysis#news) tab, what is new since you
   looked, the day's move and the earnings date you typed.
3. **Draw the plan:** a [Trade plan](learn:guide-indicators-and-analysis#trade-plan) drawing, or **Draw the plan**
   on the desk's Trigger step; the Plan tab's exit rules put the stop and the target on the tick.
4. **Ask the history:** the Trade plan's [Setup history](learn:guide-indicators-and-analysis#setup-history) tab,
   with the Plan tab's **Same time of day** for an intraday trade.
5. **Ask the odds:** the [Odds](learn:guide-indicators-and-analysis#odds) tab, with its "why" card.
6. **Check:** the [Check](learn:guide-indicators-and-analysis#check) tab, PASS or BLOCK.
7. **Alert and record:** **Alert my plan** in the Plan tab ([alerts](learn:guide-chart#alerts)), then **Record
   decision**, scored later in the [Journal](learn:guide-indicators-and-analysis#journal).

The defaults of every step are in [Settings › Day trading](learn:guide-settings#day-trading), and the same tools
answer from Claude through the [Claude skills](learn:guide-skills). The **Desk** below walks all of it for the
charted symbol.

## Opening the desk

- **Desk:** **More tabs** › **Desk** at the rail's foot (its **Market** group, beside **Scan**; pinned, an icon
  on the rail), or "Show desk" in the command palette. The panel widens as any side panel does (drag its left edge).
- The desk follows the chart: another symbol, or another Trade plan drawing selected, is another trade. With
  several Trade plan drawings it reads the selected one, else the last.
- Nothing is stored by the desk: its states are read from what the tabs already keep, so a reload shows the same
  states, except the Runs, which are kept until the app closes.

## The steps

Eleven steps, in order. A click on a step opens it; a second click, or another step, closes it.

1. **Scan:** the ORB scan's row of the symbol ([Scan](learn:guide-chart#scan)).
2. **News and earnings date:** the News tab, and the next report against the trade
   ([News](learn:guide-indicators-and-analysis#news)).
3. **Trigger:** the row's state and **Draw the plan** ([Draw the plan](#draw-the-plan)).
4. **Exits:** the Plan tab's exit rules ([Trade plan](learn:guide-indicators-and-analysis#trade-plan)).
5. **Setup history and session clock:** the History tab, then the plan on the history's paths with **Same time of
   day** ([History](learn:guide-indicators-and-analysis#setup-history)).
6. **Calibrated odds and range:** the Odds tab ([Odds](learn:guide-indicators-and-analysis#odds)).
7. **Size and evidence:** the Check tab's account, size, limits and evidence ladder
   ([Check](learn:guide-indicators-and-analysis#check)).
8. **Pre-trade check:** PASS or BLOCK with every reason, **Add to today's entries**, today's entries and **Check
   a list**.
9. **Why card:** the odds' card and the size's card.
10. **Alerts from the plan:** **Alert my plan** ([Alerts](learn:guide-chart#alerts)).
11. **Record in the journal:** **Record decision** and the journal
    ([Journal](learn:guide-indicators-and-analysis#journal)).

The line at the top counts the steps done.

## A step's state

Each step shows one state and the reason in words:

- **Done:** nothing is left to do on it.
- **Waiting:** it needs an action or time (a Run not started, a range still forming, headlines new since you
  looked).
- **Missing:** an input is not there (no Trade plan drawing, no earnings date, no bars today, a Run that failed,
  with the endpoint's reason: a History Run on 5m bars needs about a month of 5m bars before the entry).
- **Waits for the plan**, in grey: the step reads the Trade plan drawing, which is not on the chart yet. There is
  nothing to do on it now; **Exits**, the step that asks for the drawing, is the one marked Missing.
- **Blocked:** it says no (the entry window ended, the size is 0, the check is a BLOCK, a Bar Replay).
- **Stale:** it ran on another drawing or an earlier bar; run it again. A stale step feeds no later step: a moved
  drawing takes the History Run out of the size, and a new bar takes the Odds Run's probability out of the check,
  the why card and the journal.
- **Skipped** beside a state: you acted on a later step (drew the plan, ran a Run, set the alerts, recorded a
  decision) while this one waits or is missing. A step that is blocked or stale is not marked: it said no, or it
  was done before the drawing or the bar moved on. The order is a guide, not a gate.

A hidden step ([Settings](#settings)) is not listed and is not counted as skipped.

## Inside a step

An open step shows the same component as its tab, on the same data: a Run started on the desk is the Run the
Trade plan tab shows, and the account and **Enter now, at the market** chosen in one are the other's. Every
control inside a step is described in its tab's section, linked from [The steps](#the-steps).

## Draw the plan

On the **Trigger** step, once the scan has a row of the symbol with a closed 5m bar today:

- **Draw the plan** switches the chart to 5m and draws a Trade plan: the entry at the row's last closed 5m close,
  the stop by the opening-range rule (the range's mid, or its edge when that is your default of the exit form), the
  target at the R multiple of [Settings › Day trading](learn:guide-settings#day-trading), and the box to the entry
  window's end. The stop and the target are the exit rules' own answer.
- A plan the exit rules refuse is not drawn; the refusal and its fix are listed under the button.
- The drawing is an ordinary Trade plan: drag its points, or change it in the **Exits** step. A moved drawing
  makes the Runs on it stale.
- The row's last close is shown with its age. A row that matched a rule is not a buy.

## Recording from the desk

The **Record in the journal** step is the Check tab's **Record decision**, with two conditions of the desk:

- no decision without a History Run of this drawing;
- no **Record as entered** while the check is a BLOCK; **Record as skipped** stays.

The reason is written under the buttons. Both conditions are settings; with both off the desk records as the
Check tab does, and a decision recorded from either place is the same record. The Check tab itself
asks for neither.

## Bar Replay

In a Bar Replay the desk is read only: the steps show what was known at the cursor, **Record decision** and **Add
to today's entries** are disabled with the reason, and the scan's steps say the scan is of today. A seconds chart
records nothing either, as in Check.

## Settings

[Settings › Day trading › Desk](learn:guide-settings#day-trading): the two recording conditions, and which steps
are shown.
