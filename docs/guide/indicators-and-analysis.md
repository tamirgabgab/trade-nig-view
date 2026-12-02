# Indicators and analysis

Indicators are formulas over a symbol's bars, drawn on the price or in a pane of their own. The analysis tabs in the
sidebar ask a question of the active chart's bars instead (how spread out are the returns, where may the close be
in five bars, how much can a position lose) and answer it with a number, a picture and a short verdict. The same
Python code computes an indicator on the chart, in its learn page, in a backtest and in the agent.

Nothing here is a recommendation to buy or sell: each tool describes the past bars, and each section ends with what
it does **not** tell you.

## Adding an indicator

### The indicators dialog

![The Indicators dialog: the groups, the list and the preview](img/indicators-dialog.png)

Open it with **Indicators** on the top toolbar, `/` on the chart, **Add indicator** in the chart's right-click menu,
or an "Add …" command of the command palette (`Ctrl+K`).

- **Search indicators:** matches, in this order, a short name or id typed in full (`rsi`, `bb`), a short name or
  name that starts with what you typed, a word of the name, then any part of the name or description. There are no
  other aliases.
- **Indicator groups**, each with its count: **All**, **Favourites**, **Recently used** (the last six you added),
  then the six families (below). The dialog always opens on All. Favourites and the recent list are kept in this
  browser.
- **The list:** the name and short name, a line of description, and **Intraday only** for the indicators that have
  no value on daily bars (VWAP, Order Flow, Opening Range). `↑` `↓` move, `Enter` or a click adds the highlighted
  one and closes the dialog; in the list, `F` (or a click on the star) makes it a favourite.
- **Preview** (on a window wider than 760 px): the indicator with its default settings drawn on the active chart's
  last 120 bars, its description and its default inputs.
  - **Add to chart** adds it; **Learn** opens its learn page; **Favourite** stars it.
- **Close** (or `Esc`): closes the dialog without adding anything.
- A chart holds up to 20 indicators; at 20 the list is disabled and says so. The same indicator can be added twice
  with different settings (two RSIs, say).
- A new indicator starts with its default settings and is the first of **Recently used**.

### On the chart

- **Overlay or pane:** each indicator says where it belongs. Averages, bands and structure lines are drawn on the
  price; oscillators and most volatility and volume indicators get a pane of their own under the price, one pane
  per indicator (two RSIs, two panes). An indicator cannot be moved to another pane.
- **Pane height:** drag the line between two panes. The heights are saved with the layout.
- **Levels:** oscillators draw their reference lines, dashed, and shade the band between them: RSI 30, 50 and 70,
  Stochastic 20, 50 and 80, MACD 0, Hurst 0.5, Volatility Percentile 10 and 90. They come with the indicator and
  cannot be edited.
- **Its legend row** (top left for an overlay, at the top of its pane otherwise): the indicator's label (its short
  name and the inputs that differ from the defaults, e.g. `RSI 14`, `EMA 20 hl2`) and its values at the crosshair,
  or at the last bar. A `—` is a bar with no value yet (the **warm-up**, see
  [Warm-up](learn:warm-up)). Its buttons are described in [The chart area](learn:guide-chart#the-chart-area):
  **Hide**, **Edit settings**, **Learn** and **Remove** (with Undo).
- **What the values are computed on:** the bars of the chart as they are drawn. With **Heikin Ashi** the indicator
  sees the averaged bars, not the traded prices; with **ADJ** on, the dividend-adjusted prices. During a replay
  each value uses only the bars up to that point.
- **Where they are kept:** an indicator belongs to its chart, not to the symbol: changing the symbol keeps it. The
  chart's indicators and their settings are saved with the layout; adding, removing and every change of a setting
  is a step of Undo.

### Indicator settings

**Edit settings** in a legend row (or the Object tree, or the command palette) opens a panel on the right of the
chart, titled with the indicator's label. Every change applies at once: there is no OK or Cancel, and Undo takes
a change back.

- **Inputs**, in the order of the indicator's definition:
  - a number (a length, a multiplier): applied a quarter of a second after you stop typing; a number outside the
    allowed range is not applied and the field says what it needs;
  - a checkbox (a switch): applied at once;
  - a list (a type of average, a session): applied at once. **Source** chooses the price the formula reads:
    close, open, high, low, hl2 (the high and low's middle), hlc3, ohlc4 or hlcc4.
  - An input that only matters when another is on is greyed out until it is (RSI's **Smoothing length** while
    **Smoothing** is None).
- **Style:** for each line, its **colour** and **line width** (1 to 4 px). Markers and background tints have no
  style.
- **Reset to defaults:** the inputs and the style back to the indicator's own defaults.
- **Close**, the `×` or `Esc` close the panel; a number still being typed is applied first.

## Reading the indicators by family

The dialog groups the 42 indicators in six families. Each indicator has a learn page with its formula, defaults,
how to read it, its pitfalls and an exercise; this section only says what the family is for. Every indicator is
computed on past bars only: its value at a bar never uses a later bar.

### Moving averages

An average smooths the price so its direction is easier to see; the price above a rising average, or a fast
average above a slow one, is how a trend is usually described. Every average trades **lag** for **noise**: a short
or "fast" one turns early and often, a long or adaptive one turns late but seldom
([Lag and noise](learn:lag-and-noise)). They differ in how they weigh the bars.

- [SMA](learn:sma), [EMA](learn:ema), [WMA](learn:wma), [SMMA](learn:smma) (Wilder's), [SWMA](learn:swma): fixed
  weights.
- [DEMA](learn:dema), [TEMA](learn:tema), [ZLEMA](learn:zlema), [HMA](learn:hma), [LSMA](learn:lsma),
  [ALMA](learn:alma), [T3](learn:t3): built to lag less.
- [KAMA](learn:kama), [McGinley Dynamic](learn:mcginley): change their speed with the market.
- [VWMA](learn:vwma): weighted by volume.
- [Moving Average](learn:moving-average) (any of the types), [MA Cross](learn:ma-cross) (two averages and their
  crossings), [MA Ribbon](learn:ma-ribbon) (four averages as a fan).

### Bands and channels

A band around the price shows what counts as a usual distance from it. A close outside the band is unusual for
that band's width, which says nothing by itself about what comes next: in a trend the price can ride a band for
weeks.

- [Envelope](learn:envelope): an average plus and minus a fixed percentage.
- [Bollinger Bands](learn:bollinger-bands): an average plus and minus a multiple of the standard deviation, so the
  bands widen when the price moves more.
- [Donchian Channels](learn:donchian-channels): the highest high and lowest low of the last bars.

### Oscillators

An oscillator turns the price into a number in a fixed range or around zero, in its own pane: how far the last
moves went one way, or how a fast average sits against a slow one. Its levels (RSI's 30 and 70) mark extremes of
the oscillator, not of the price.

- [RSI](learn:rsi), [Stochastic](learn:stochastic), [MACD](learn:macd).
- [Variance Ratio and Hurst Exponent](learn:market-regime): whether the returns have trended or mean-reverted, with
  a significance test; the Regime tab (below) is their long form.
- [Forecast: P(up)](learn:forecast-probability): the chance, estimated from the past, that the close is higher in
  a few bars.

### Volatility

How much the price moves, whichever way. Volatility clusters: calm and wild periods each tend to last, which is
why it can be estimated and, roughly, forecast, while the direction cannot.

- [ATR](learn:atr): the average bar size in price, gaps included.
- [Historical Volatility](learn:historical-volatility) and its **Volatility Percentile**: the annualised
  volatility in %, and where the latest sits among its last 252 values (a year of daily bars).
- [VaR Bands](learn:value-at-risk): the range the next close stays within at 90, 95 and 99 %, by the past, with a
  mark where a close broke out.

### Volume

How much traded, and on which side. Volume confirms or questions a move; it does not predict one.

- [OBV](learn:obv): volume added on up bars and taken away on down bars.
- [VWAP](learn:vwap): the day's volume-weighted average price (intraday bars only).
- [Volume SMA](learn:volume-sma): the average volume, drawn over the volume bars.
- [Order Flow](learn:order-flow): the volume bought against the volume sold (intraday, for symbols whose trades were
  downloaded, see the Data chapter).
- [Auction Volume](learn:auction-volume): the opening and closing auctions' share of the day's volume.
- [News](learn:news): headlines per bar against the usual count.

### Structure

Reference prices that traders watch: previous highs and lows, the day's first range, swing points, and the
calendar.

- [Previous High/Low/Close](learn:previous-hlc) of the day, week or month.
- [Pivot Points High/Low](learn:pivots): swing highs and lows, drawn once they are confirmed some bars later.
- [Opening Range](learn:opening-range): the high and low of the session's first minutes (intraday, regular hours).
- [Market Regime](learn:market-regime): a tint behind the bars, trending or mean-reverting.
- [Calendar](learn:calendar): the weekday, day, month and trading-day counters, for strategies.

Other learn pages explain the ideas behind them: [Bars and sessions](learn:bars-and-sessions),
[Adjusted prices](learn:adjusted-prices), [Look-ahead and replay](learn:lookahead-and-replay),
[Combinations](learn:combinations) and the [Glossary](learn:glossary).

## The analysis tabs

ANALYSIS_TABS_TODO
