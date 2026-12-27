# ADR 0282 — Hindsight's pictures: the money over time, painted by what was held, and the net profit between deposits

- Status: Accepted (2026-12-27)
- Round: MX3b of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0280 (the replay, which keeps every day), 0281 (the tab), 0193 (the page charts' kit),
  0254 (Hide amounts) and 0105 (numbers on screen). No new dependency, no change of `app.db` or of any existing number; no Claude tool reads it.

## Context
MX3a says what the best route left and lists what was done. The user asked for a graph of the money, net, linear or logarithmic, with a colour for each stock or fund, and for the net profit
between deposits.

Asked before building, the user chose: the scale opens on **Auto**; the **equal split and the S&P 500 are off** until asked for; with **one deposit** the profit is cut **by year**.

## Decisions
### The line is what is left if all of it is sold that day
After the commission and the tax, as the replay already keeps it. A switch then moves it by its commissions alone, less the tax they save, because the gain's tax was off the line before the sale. The
same line in shekels of the first day, and what was held before a sale's costs and tax, are one choice away. Nothing net is drawn beside the last one.

### Painted by what was held
- **Linear:** the day's holdings are stacked. Each part is the line times its share of the value held, so the parts add up to the line on every day. The axis starts at zero, zoomed or not: over
  any other foot the parts would be out of proportion.
- **Log:** parts do not add up by eye there, so the area has the colour of the largest holding alone, and a strip under the graph shows every share out of 100%.
- **Auto** is log when the money is under a quarter of its top for half of the days. The rule of the backtest's equity graph (the line fills under a quarter of the axis) asks about two lines beside each
  other and does not fit one line that grows from its deposits.
- **Cash** is grey and hatched. A name is written on every area with room for it, so the graph reads with the colours off.

### Twelve colours, found by a search
Four series colours existed. Eight more were chosen by a search over the lightness, the chroma and the hue for the widest gap of the closest pair, over **all** pairs and not neighbours only, since any two
stocks may touch. The light themes hold the same hue families. The closest pair is at 12 or more (OKLab ×100) with full colour vision and 5 or more under red-green blindness, in all eight themes; the eight new ones
have 3:1 on every panel. Five is under the 8 that would let a colour stand alone, which twelve colours cannot reach, so every mark is named too.

A colour belongs to its name: it is kept in the browser with the form, a new name takes one that no other name has while there is one, and the user's own colour stays until it is reset. Past twelve names the ones
held least share a grey.

### The net profit between deposits
With $W$ the net line just before a deposit and $D$ the deposit, $P_k = W_{k+1} - W_k - D_k$. The same function cuts the plan by month, quarter or year, where a cut is at the close of a period's last
day and $D$ is all that came in during it. The percent is out of the money at the start and what was put in. The real profit is in shekels of the first day, each sum over the CPI of its own day, so it adds up as well.

### What is sent
A plan of up to 2,000 days is sent whole. A longer one is thinned to the lowest and the highest day of each of 1,000 parts, and always keeps the day of every row of the table and the day before it.

### The graph and the table
A click on a mark opens the rows of its day, whatever was filtered. A row's date marks its day on the graph, which leaves a zoom that does not hold it.

### Two repairs of shared code
- **Download PNG** kept an inline style over the paint it had copied, and a theme's variable is not in the picture: the areas came out black. The copied paint now wins.
- The Planner charts' rule for their hidden circles also hid the circle of the **Reset zoom** icon.

## What the review found
Six findings, all fixed, each held by a test: a guide picture not yet taken; a trade's mark that showed only its day's deposit when the table was filtered; a decision that changed nothing thinned out of a long line; the page going to the
marked row again each time the Planner was opened; a line beside the route that broke where an account reached zero on a log scale; a marked day out of a zoom.

## How it is held
- **The line and the cuts:** each cut added up again from the replay's own days; 10% a year by hand; every cut's sum is the net profit, nominal and real; the switch of two flat stocks costs its commissions less their tax.
- **The endpoint:** the line ends at the final sum, and on the day of every row it is the row's net, thinned or not.
- **The screen:** the parts add up in each of the three lines; Auto, Linear and Log; the marks and the filters both ways; a colour of one's own, reset and kept.
- **The colours:** every pair and every panel in the eight themes (`tokens.test.ts`).
- The demo's steps 2262 to 2266 as an E2E test, and 2267 on the user's own data in the demo day.

## Consequences
- MX4's split holdings and MX5's comparisons draw on the same graph and the same twelve colours.
- *Left for later:* the graph of the deposits before a run (MX5); a colour beside the names of the form, where a stock may not be held at all.
