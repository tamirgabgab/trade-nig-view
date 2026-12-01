# ADR 0074 — Look and feel II: the analysis panels open on a verdict (G2)

- Status: Accepted (2026-12-01)

## Context
Regime, Forecast, Risk, Volatility and Trade plan opened on their tables: the answer had to be found among
up to six sections (`docs/DESIGN_PLAN.md`, finding F6). G2 puts the answer first without losing anything and without
claiming more than the statistics hold. The user's answers (2026-12-01, recorded in the plan): a badge and one key
number (A), the volatility's rank as a horizontal bar (A), the details folded and closed, remembered per panel, and
the headline rules as written.

## Decision
- **A verdict card** at the head of each panel (`VerdictCard`, named "Headline"): a status badge that names the
  verdict in words, one key number at 20 px / 600, a caption with its interval, test or "not tested", and a few
  secondary numbers. `.ux-profile.md` allows this one badge (approved 2026-12-01): a 1 px border, no fill, the down
  colour only for a rejection.
- **The rules are pure functions** (`components/verdicts.ts`), from the response alone; every branch is tested:
  - *Regime:* the label of the bootstrap test at 5 % ("Trending", "Random", "Mean-reverting") and, from
    `highVolatility`, "calm" or "wild" (none when unknown); the key number is the bootstrap p (3 decimals, the details'
    own). "Random" says *no evidence of memory*, never *no memory*. A chart tint (the 2.49 test) that reads otherwise
    is said in the caption. Facts: Chow-Denning z, Hurst with the band of a walk.
  - *Forecast:* at the last bar ahead, the median close (the chart's decimals), the 80 % range and P(up). The badge is
    the model's out-of-sample pinball loss against the naive forecast at that horizon, signed, and always "not
    tested": the response holds no significance test. Without a positive naive loss or the model's own row: "Not
    validated at this horizon".
  - *Risk:* the FHS VaR at the side, horizon and confidence picked, ES second (in money with a position). The
    backtests are of the next bar only: there the badge is "Backtest: rejected at 5 %" when any of the Kupiec,
    Christoffersen or Z2 p-values is below 0.05 (in the down colour), else "not rejected", never "passes"; on a
    longer horizon it says "Backtested on the next bar only". The card prints these p-values with 3 decimals (the
    table's 2 could show "0.05" beside "rejected").
  - *Volatility:* the main horizon's volatility with its 95 % interval (the table's units and rounding). The gauge
    is the squeeze's rank among the last year with its threshold shaded when the response has one, else the rank
    in the history with no zone; the badge is "In a squeeze" or that same rank, named ("· last year" or "· history"),
    so the bar and the words never disagree. The expansion's evidence is the details' own wording.
  - *Trade plan:* the expected result in R over the past paths, with "No interval on the mean"; target first with the
    range the order inside a bar leaves (not a confidence interval); "no edge" when Kelly is not positive, as the
    table says. With no path that reached the entry, that sentence.
- **One set of formatters** (`components/formatStats.ts`) for the cards and the tables, so a number reads the same in
  both; a test renders each card's key next to its details and finds it there.
- **The details fold** under the card in a native `<details>` ("Details"), closed at first and then as the user left
  it, per panel (`store/foldStore.ts`, `chartlab.folds`). The details stay mounted while closed, so their own selects
  keep their state. Nothing shown before G2 is removed; the "From past bars only … not investment advice" note stays
  visible under the fold. What the user asked to compare is not folded: a forecast from a past bar (the context
  menu, or a replay) shows "Forecast vs actual" above the details, and a plan drawn in the past shows "What
  happened" under its card.
- **Risk's selects** (side, horizon, confidence) move to the panel's settings row, above the card, so the card and
  the tables read one view; the learn page's widget keeps its own selects. E6's "Volatility by" and estimator
  selects, and E6's message with no number, are unchanged. The selects stay while a new response loads.
- **Loading** uses G0's `Skeleton`; the error paths are unchanged.
- **Replay** shows the cursor's verdict, never a later one: the card is computed from the response, which already
  follows `keepsPrevious` (a step back shows the skeleton, not the later answer); a test holds a step back's
  response and checks the later verdict is gone.
- **The tables' scroll containers** in the details take keyboard focus (`tabIndex=0`, a named group, the global focus
  ring), so a wide table can be scrolled without a mouse (axe's scrollable-region-focusable); this reaches the
  learn pages' widgets too.

## Verified
- Unit: every branch of the five rules, the fold store's sanitiser, the panels (card first, details folded until
  asked, the fold remembered, one set of Risk selects), the replay step back, and each card's key in its details.
- E2E: the specs that read the tables open the fold first; the axe scan covers the five cards and their opened
  details, Trade plan included.
- No numeric result changed: no backend file is in the diff, and the cards show the response's numbers with the
  tables' rounding.

## Consequences
- A first look at a panel is one card; the tables are one click away and stay open once opened.

## Alternatives considered
- **A summary line instead of a card:** rejected by the user (option A, a badge and one key number).
- **A circular gauge for the volatility's rank:** rejected for a horizontal bar (option A), which reads the zone and
  the mark at once.
- **Words such as "passes" or "significant edge":** rejected; a backtest that does not reject is not a pass, and the
  forecast's loss against naive has no test.
