# ADR 0116 — The line's source and the Price indicator

- Status: Accepted (2026-12-05). The user's request during UX11: see one field of the bar (only the high, only the
  close) instead of candles, and compare that field across symbols ("like the simplest indicator, where you pick only
  o/h/l/c").

## Context
A Line or Area chart drew the close, and so did every compared symbol; there was no way to see the highs or the lows
alone, nor an indicator that is just a field of the bar. The backend already had Pine's sources (`core.source`:
open, high, low, close, hl2, hlc3, ohlc4, hlcc4) behind every indicator's `source` param.

## Decision
- **The line's source**: `lineSource` (open, high, low or close; default close) is a chart setting beside the chart
  type, kept per chart of the grid, in the browser and in layouts (`line_source` on a layout's chart, default
  `close`, so older layouts read as before). It applies on Line and Area only: there `ChartEngine` draws that field
  for the main line and for every compared symbol, and the compare legend shows the same field; beside candles or
  bars the compares stay on the close.
- **The menu**: the Chart type menu holds two named radio groups (`ActionMenu` items gained `group`), the chart
  types and "Source: Open/High/Low/Close". A source picked on candles or bars turns the chart into a Line, so a pick
  always shows.
- **The Price indicator** (`price`, category structure, overlay): `y_t = source(bar_t)` with the usual `source`
  param (the averages too), no warm-up, no lookback. Tested as a DUT: hand vectors per source, a golden scalar loop on
  every golden bar, TA-Lib's MEDPRICE, TYPPRICE, AVGPRICE and WCLPRICE for the averages, and hypothesis with
  `check_no_lookahead`. Learn page `docs/indicators/price.md`.

## Consequences
- "The highs of AAPL and MSFT" is Line, Source: High, Compare MSFT; a field over the candles is the Price indicator.
- The source is O/H/L/C only for the chart; the averages are the indicator's.
