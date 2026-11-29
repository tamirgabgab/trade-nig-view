# ADR 0044 — The backtest results under the chart, and the trades on it (B2)

- Status: Accepted (2026-11-28)

## Context
B2 of `docs/PHASE4_PLAN.md`: the results of a backtest beyond B1's one table (the equity curve against buy-and-hold
with the drawdown, every trade with a click to it on the chart, a monthly heat map) and the trades on the chart. The
side panel is about 300 px wide. The user's answers before B2 (2026-11-28): a panel under the chart, like a strategy
tester; markers and a box for each trade; the strategy, buy-and-hold and both drawdowns in the equity chart; the
strategy alone in the heat map (buy-and-hold in its tooltip); an idea's results from a Results button, the split
marked; All, Long and Short columns now; the panel opens after each run; results are not kept across a reload.

## Decision
- **Backend:** `/api/backtest` adds `sides` (`metrics.trade_stats` of all, long and short closed trades: count, net
  profit, win rate and profit factor as `compute` counts them, average, best and worst return, average win and loss,
  bars held) and `months` (`research.by_month`, which shares `by_year`'s rule: each month's last close against the
  previous one's, the capital for the first, none after a ruin). The trades and both equity curves were already in
  the answer.
- **One run, shared:** the last backtest (its query and, for an idea, the first out-of-sample day) lives in the
  Strategy tab's store, with the capital and the cost. The tab, the panel and the chart read the same react-query
  entry, so nothing runs twice.
- **The panel** (`BacktestPanel`, a grid row under the chart, beside the left toolbar and the side panel, only while
  open): tabs Overview (an SVG of the equity against buy-and-hold, a log scale on request, the idea's split as a
  line, both drawdowns under it, a readout of the bar under the pointer; each column of pixels keeps its lowest and
  highest point, so a long history draws fast without losing a spike), Performance (the metrics against
  buy-and-hold, and the trades by side), Trades (every trade with the running net profit, MFE and MAE; its number
  scrolls the chart to it, switching to the run's symbol and bars first and loading older pages until its bar is in)
  and Monthly (years by months and the year, green or red by size; the tooltip adds buy-and-hold's month). It opens
  after each run, closes with ×, reopens from the tab; its height is dragged at its top edge (the side panels'
  `ResizeHandle`, now with a top edge), remembered, and capped so the chart keeps 200 px. A trade click waits for the
  bars of the symbol switched to (not the previous symbol's, kept while they load), loads older pages while the trade
  is older than them, and drops a bar it cannot find (or a switch a replay holds back) instead of keeping it pending.
  A win is a return above zero everywhere (the backend's rule): the stats, the table's colours and the boxes.
- **On the chart** (`chart/tradeLayer.ts`, a primitive under the bars): a box from each trade's entry bar and price
  to its exit bar and price, green for a profit and red for a loss, with its net return; an arrow at each entry and a
  dot at each exit through the series' markers. Shown only for the strategy in the tab (as the tab shows its result),
  on the run's symbol and bars, toggled in the tab; in a replay only the trades whose exit bar is shown. The log scale
  pads by a ratio, and the long arrays are scanned with loops (a spread of 100,000 bars overflows the call stack).
- **Tests:** hand vectors of `trade_stats` (and the same win rate, profit factor and average as `compute`) and
  `by_month` (a ruin, a month after it); the API (the sides add up, the months chain to the final equity from the
  capital); Vitest for the drawdown, the decimation (no spike lost), the heat map's grid and shades, the markers, the
  panel's tabs, a trade click, the chart's trade boxes and loading older pages to reach a trade; E2E for the panel and
  an idea's Results.

## Consequences
- + A run reads like a strategy tester: where it earned, where it lost, trade by trade, month by month.
- + The run in the store is what B4's walk-forward and B6's replay can show the same way.
- − The panel takes chart height while open; it closes with one click.
- − A box's prices are the backtest's bars; on the chart's other price adjustment (ADJ off) they can sit slightly off.
