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

Open it with **Indicators** on the top toolbar, `/` on the chart, or **Add indicator** in the chart's right-click
menu. The command palette's "Add …" commands (`Ctrl+K`) add an indicator at once, without the dialog.

- **Search indicators:** matches, in this order, a short name or id typed in full (`rsi`, `bb`), a short name or
  name that starts with what you typed, a word of the name, then any part of the name or description. There are no
  other aliases.
- **Indicator groups**, each with its count: **All**, **Favourites**, **Recently used** (the last six you added),
  **Templates** (the saved [indicator templates](#indicator-templates)), then the families (below; on screen **Moving averages**, **Bands & channels**, **Oscillators**,
  **Volatility**, **Volume** and **Structure**). The dialog always opens on All. Favourites and the recent list are kept
  with the settings, in `app.db`.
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

### Indicator templates

A template is a named set of indicators: each one's settings and its own interval, if any, the colour, width, dash
and visibility of each line, and the height of its pane. It does not hold the chart's type, scale or background (a [layout](learn:guide-chart#layouts)
or the default chart does). Templates are kept on the backend, in `app.db`, so the daily backup holds them, and
Settings' **Export…** writes them into the settings file beside the settings.

- **Templates**, in the Indicators dialog's groups, lists every template by name, with its indicators (`EMA 50, RSI
  14`) under the name. The preview shows them one per line. Typing filters by name or indicator id.
- **Save as template…** saves the active chart's indicators under a name you type (**Template name**, then **Save
  template**). A name that is already a template asks **Replace template "…"?** first; Undo in the next message puts
  the old one back.
- **Replace** puts the highlighted template's indicators on the active chart in place of the ones there. **Add** puts
  them beside the ones there: an indicator already on the chart with the same settings is skipped. If the chart would
  pass 20 indicators, Add stops at 20 and the message names the ones left out. `Enter` or a click on a template is
  Add. Either one is a single step: **Undo** in the message, or `Ctrl+Z`, puts back what was there.
- **Rename…** gives the highlighted template another name. **Delete** removes it. Each has an Undo in its message.
- **Can't apply:** a template is applied only when every indicator in it is exactly what the indicator list has
  today: the indicator still exists, its version is the same, its parameters are the same set, each value is in its
  limits, and each styled line still exists. Otherwise the row says **Can't apply** and lists every problem, Replace
  and Add are off, and nothing on the chart changes. To fix one, put the indicators on the chart again and save over
  it, or delete it. The version changes when an indicator's computation changes, so a template saved before such a
  change stops applying until you save it again.
- A template applies with exactly its own settings and colours: your [my defaults](#indicator-settings) for an
  indicator are not used. In a grid of charts it goes on the active chart only.
- In the command palette (`Ctrl+K`): **Apply template: *name* (Replace)** and **(Add)** for each template, and **Save
  indicators as template…**.
- **Import…** in Settings brings a file's templates back merged by name: one in the file replaces the template of the
  same name, the others stay. A settings file exported before templates existed leaves them as they are.

### On the chart

- **Overlay or pane:** each indicator says where it belongs. Averages, bands and structure lines are drawn on the
  price; oscillators and most volatility and volume indicators get a pane of their own under the price, one pane
  per indicator (two RSIs, two panes). An indicator cannot be moved to another pane.
- **Pane height:** drag the line between two panes. The heights are saved with the layout.
- **Levels:** oscillators draw their reference lines, dashed, and shade the band between them: RSI 30, 50 and 70,
  Stochastic 20, 50 and 80, MACD 0, Hurst 0.5 and Volatility Percentile 10 and 90, among others. They come with the
  indicator and cannot be edited.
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
    allowed range is not applied, and once you leave the field it says what it needs;
  - a checkbox (a switch): applied at once;
  - a list (a type of average, a session): applied at once. **Source** chooses the price the formula reads:
    close, open, high, low, hl2 (the high and low's middle), hlc3, ohlc4 or hlcc4. **Benchmark** (beta,
    correlation and relative strength) is a symbol of the universe, or **Auto**: the stock's sector ETF, SPY for
    any other dollar symbol, none for shekel symbols and crypto (nothing drawn rather than a guess);
  - a day (the Anchored VWAP's **Anchor**): typed or picked on the calendar, it starts at that day's first bar;
    **Pick on chart** closes the panel and the next click on a bar anchors it there, to the bar (`Esc` cancels).
  - An input that only matters when another is on is greyed out until it is (RSI's **Smoothing length** while
    **Smoothing** is None).
  - **Interval:** **Chart's** (the default), or **1h**, **4h**, **1D**, **1W** or **1M**: the indicator is
    computed on that interval's bars and each bar of the chart shows the value of the last of them closed by
    then, drawn as steps; the legend adds the interval ("EMA 20 (1D)"). A daily value reaches the hours of the
    **next** session (it is final only at the close), a weekly one the next week, a monthly one the next month,
    and a 4h block the hours after it ends. So a replay and the newest, still-open bar never show a longer bar
    that has not closed. On a chart of the same interval it is drawn as usual; on a longer chart nothing is
    drawn and the legend says "Needs a chart shorter than 1D" (the setting is kept for a shorter chart). The
    alerts made from it and a strategy's condition with the same interval read the same values. Indicators
    anchored to a session or a time (VWAP, Anchored VWAP, the opening range, order flow), those reading data
    attached to a bar (news, auction volume), those reading earlier periods already (the calendar, the ESPP price,
    the previous period's high, low and close), and pivots have no Interval field. With extended hours on, a 1h or
    4h value reaches the bars after its block's nominal end (a 13:30 block at 17:30), so the post-market's first
    bars still show the block before.
- **Style:** for each output, **Visible** (shown or hidden), its **colour** and **line width** (1 to 4 px), and for
  a line its **line style** (solid, dashed or dotted). Markers and background tints have no style.
- **Reset to defaults:** the inputs, the interval and the style back to my default of this indicator, or its own
  defaults when none is saved.
- **My default:** **Save as my default** keeps the inputs, the interval and the style that differ from the
  indicator's own defaults; a new one of this indicator opens with them, while the ones already on a chart, in a layout or in
  the default chart keep theirs. **Reset to app default** forgets my default and puts this one back on the
  indicator's own defaults, with **Undo**. Both are listed in
  [Settings › Indicators & drawings](learn:guide-settings#indicators-drawings).
- **Close**, the `×` or `Esc` close the panel; a number still being typed is applied first.

## Reading the indicators by family

The dialog groups the indicators in seven families. Each indicator has a learn page with its formula, defaults,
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
- [Keltner Channels](learn:keltner): an EMA plus and minus a multiple of the ATR, with the **squeeze** shaded where
  the whole Bollinger Bands fit inside it (a quiet stretch).
- [Supertrend](learn:supertrend): a trailing stop line a multiple of the ATR from the price, green below it in an
  up trend and red above it in a down trend.
- [Chandelier Exit](learn:chandelier-exit): a trailing stop 3 ATR (22) from the highest or lowest close, green
  under the bars while long and red over them while short, with Buy and Sell where it flips; alerts read its
  direction (1, −1).
- [Parabolic SAR](learn:parabolic-sar): a trailing stop drawn as dots, under the bars in an up trend and over them
  in a down trend, that flips to the other side when the price crosses it.
- [Ichimoku Cloud](learn:ichimoku): the Conversion and Base lines (midpoints of the last 9 and 26 bars' ranges), the
  Lagging span (the close, drawn 25 bars back) and the cloud between the two leading spans, drawn 25 bars **ahead**,
  past the last bar (scroll right to see all of it): green where span A is above span B, red where it is below. The
  values never read a later bar; only the drawing moves. Rules can read the lines and the cloud under the bar
  (**Cloud A** and **Cloud B**, not drawn), not the Lagging span.

### Oscillators

An oscillator turns the price into a number in a fixed range or around zero, in its own pane: how far the last
moves went one way, or how a fast average sits against a slow one. Its levels (RSI's 30 and 70) mark extremes of
the oscillator, not of the price.

- [RSI](learn:rsi), [Stochastic](learn:stochastic), [MACD](learn:macd).
- [Stochastic RSI](learn:stochastic-rsi): the Stochastic of the RSI, where the RSI sits in its own range of the
  last 14 bars, 0 to 100 (K and D, levels 80 and 20).
- [ADX / DMI](learn:adx): how strong the trend is (ADX, under 20 none, over 25 one), and which side leads (+DI
  against -DI).
- [CCI](learn:cci): how far the price is from its average in mean deviations (±100 the usual band), with its
  average (SMA 5) on at first.
- [Williams %R](learn:williams-r): where the close sits in the last bars' range, from −100 (the low) to 0 (the high).
- [Aroon](learn:aroon): how recent the highest high (Up) and the lowest low (Down) of the last 14 bars are, 0 to 100.
- [Rate of Change](learn:roc): the percent change over the last 9 bars, around a zero line (the expressions'
  `pct(close, 9)`).
- [12-1 Momentum](learn:momentum-12-1) and [52-week High](learn:high-52w): the year's return without its last
  month, and the close as a share of the year's high; the two with published evidence behind them (see their
  pages, and their limits).
- [Variance Ratio and Hurst Exponent](learn:market-regime): whether the returns have trended or mean-reverted, with
  a significance test; the Regime tab (below) is their long form.
- [Vortex Indicator](learn:vortex): the highs' reach above the earlier lows (VI+) against the lows' reach below
  the earlier highs (VI−), each as a share of the true range; VI+ above VI− is an up trend.
- [Efficiency Ratio](learn:efficiency-ratio): the net move of the last 10 bars over the path walked, 0 (no
  progress) to 1 (a straight line), with no direction; KAMA's ratio on its own.
- [Chande Momentum Oscillator](learn:chande-momentum): the gains less the losses of the last 9 bars over their
  sum, −100 to +100 (Chande's ±50 levels).
- [Ultimate Oscillator](learn:ultimate-oscillator): buying pressure over the true range on 7, 14 and 28 bars,
  weighted 4, 2 and 1, 0 to 100 (levels 70 and 30).
- [TRIX](learn:trix): the change of a triple EMA (18) of the log close, about basis points a bar, around 0.
- [Know Sure Thing](learn:kst): four smoothed rates of change (10 to 30 bars) weighted 1 to 4, with a signal line.
- [Coppock Curve](learn:coppock): a WMA of a 14- and an 11-bar rate of change, built for monthly bars.
- [Rolling Autocorrelation](learn:rolling-autocorrelation): whether a bar's move carried into the next one over the
  last 63 bars (above 0) or reversed (below 0), with the dashed 95 % band of pure noise.
- [Rolling Sharpe Ratio](learn:rolling-sharpe): the last 63 bars' average return for each unit of its noise, a year,
  over a risk-free rate you set there (0 by default). Very noisy on short windows.
- [Forecast: P(up)](learn:forecast-probability): the chance, estimated from the past, that the close is higher in
  a few bars.

### Volatility indicators

How much the price moves, whichever way. Volatility clusters: calm and wild periods each tend to last, which is
why it can be estimated and, roughly, forecast, while the direction cannot.

- [ATR](learn:atr): the average bar size in price, gaps included.
- [Historical Volatility](learn:historical-volatility) and its **Volatility Percentile**: the annualised
  volatility in %, and where the latest sits among its last 252 values (a year of daily bars).
- [VaR Bands](learn:value-at-risk): the range the next close stays within at 90, 95 and 99 %, by the past, with a
  mark where a close broke out.
- [Squeeze Momentum](learn:squeeze): Bollinger Bands (20, 2.0) inside the Keltner Channel (20, 1.5) mark a quiet
  market, with a momentum histogram and a dot on the zero line: red when the squeeze is on, green when it is off,
  blue when mixed. Alerts read its state (1, 0, −1). A BB multiplier of 1.5 gives LazyBear's script's values.
- [Rolling Skewness](learn:rolling-skewness): below 0 the falls of the last 63 bars were sharper than the rises, above
  0 the rises.
- [Rolling Kurtosis](learn:rolling-kurtosis): how much of the volatility came from a few large bars; 0 is a normal
  distribution's.
- [Volatility of Volatility](learn:volatility-of-volatility): how unsteady the 21-bar volatility was over the last 63
  bars, in % of its average.
- [Drawdown from the Peak](learn:drawdown): how far the close is under its highest close of the last 252 bars, in %.
- [Choppiness Index](learn:choppiness): the true ranges of the last 14 bars against their high-low span, near 100
  choppy and near 0 trending, with levels at 61.8 and 38.2; no direction.

### Volume

How much traded, and on which side. Volume confirms or questions a move; it does not predict one.

- [OBV](learn:obv): volume added on up bars and taken away on down bars.
- [MFI](learn:mfi): an RSI of the typical price weighted by volume, 0 to 100.
- [Accumulation/Distribution](learn:accdist): volume weighted by where each close sits in its bar's range, added
  up; [Chaikin Money Flow](learn:cmf) is the same over the last 20 bars as a share of their volume (−1 to +1), and
  the [Chaikin Oscillator](learn:chaikin-oscillator) is the A/D line's fast average minus its slow one.
- [Elder Force Index](learn:efi): an average of each bar's price change times its volume.
- [Klinger Oscillator](learn:klinger): volume signed by the typical price's direction, a fast average minus a slow
  one, with its signal line.
- On a symbol without volume (an index, a currency pair), an indicator that reads volume says so in its legend:
  "No volume on SPX: MFI reads volume". MFI and CMF have no values there; OBV, A/D, the Chaikin Oscillator, the
  Force Index, Klinger and Volume SMA draw their line at 0.
- [VWAP](learn:vwap): the day's volume-weighted average price (intraday bars only).
- [Anchored VWAP](learn:avwap): the volume-weighted average price since a bar you choose, placed with the drawing
  toolbar's Anchored VWAP tool.
- [RVOL](learn:rvol): the bar's volume against the usual volume at the same time of day over the last sessions
  (on daily bars, the last days).
- [Volume SMA](learn:volume-sma): the average volume, drawn over the volume bars.
- [Order Flow](learn:order-flow): the volume bought against the volume sold (intraday, for symbols whose trades were
  downloaded, see the Data chapter).
- [Auction Volume](learn:auction-volume): the opening and closing auctions' share of the day's volume.
- [News](learn:news): headlines per bar against the usual count.

### Structure

Reference prices that traders watch: previous highs and lows, the day's first range, swing points, and the
calendar.

- [Price](learn:price): one field of the bar (open, high, low, close or an average) as a line.
- [Previous High/Low/Close](learn:previous-hlc) of the day, week or month.
- [Pivot Points High/Low](learn:pivots): swing highs and lows, drawn once they are confirmed some bars later.
- [Opening Range](learn:opening-range): the high and low of the session's first minutes (intraday, regular hours).
- [Market Regime](learn:market-regime): a tint behind the bars, trending or mean-reverting.
- [Calendar](learn:calendar): the weekday, day, month and trading-day counters, for strategies.
- [ESPP Price](learn:espp-price): what an employee stock purchase plan with a lookback would have paid on each
  bar, the band to the price tinted, and an optional RSU grant value line (the mean of the 30 days before).

### Versus a benchmark

How the symbol moves against another symbol, chosen in its settings (**Auto**: its sector ETF, else SPY). Where the
benchmark has no bar the value is empty, never a guess. A line that is empty throughout says why in its legend:
"No automatic benchmark for TEVA.TA: choose one" (Auto has none for a symbol in another currency, a crypto or SPY
itself), "5m bars of SPX could not be loaded" (no source has them on this interval, or its source failed), or "Too few
bars in a row shared with BTC" (fewer than its length: on an intraday chart their hours differ).

- [Beta](learn:beta-vs): how far the symbol moves for each 1% of the benchmark, over the last 60 bars.
- [Correlation](learn:corr-vs): how closely the two move together, from -1 to 1.
- [Relative Strength](learn:rel-strength): the price over the benchmark's, rising while the symbol does better;
  or its change over the last 63 bars.
- [Rotation](learn:relative-rotation): how strong the symbol is against the benchmark and whether that strength is
  growing, both around 100, with the quadrant as a number in the legend (1 leading, 2 weakening, 3 lagging,
  4 improving) that an alert can read.

Other learn pages explain the ideas behind them: [Bars and sessions](learn:bars-and-sessions),
[Adjusted prices](learn:adjusted-prices), [Look-ahead and replay](learn:lookahead-and-replay),
[Combinations](learn:combinations) and the [Glossary](learn:glossary).

## The analysis tabs

They are in the sidebar's **Analysis** group, under **More tabs** unless pinned
([The sidebar](learn:guide-chart#the-sidebar)). Each reads the active chart's symbol, interval and ADJ, and stops at a
replay's cursor, so it answers as of that bar with only the bars before it.

- **The verdict card** (**Headline**) on top of Forecast, Volatility, Regime, Risk, Trade plan and News gives the
  answer in one number, a line and a badge. **Details** under it unfolds the tables and charts behind it; each tab
  remembers whether you left it open. Statistics, Equity compare, Phase plane and Schematic show their results directly.
- Statistics works on the bars the chart has loaded, in the page; the others are computed by the backend on the
  real bars (the chart type does not change them) and need at least 1-minute bars: on a seconds interval they say
  so.
- Every number is a description of this symbol's past. A test that "rejects" or finds "no evidence" is a
  statement about that past at the stated level, not a forecast that it will hold.

### Statistics

![The Statistics tab with a range drawn on the chart](img/statistics.png)

What it is for: the distribution of the returns of the bars inside a range you draw: their mean, spread and
extremes, and how the returns change from bar to bar.

- **Pick the Statistics tool** (before there is a range): selects the Statistics tool of the drawing toolbar. Drag
  across the bars to study; the tab reads the selected range, or the last one drawn.
- **Returns:** **Log** (the default, $\ln(C_t/P_t)$) or **Simple** ($C_t/P_t - 1$).
- **From:** **Previous close** (the default: close to close, so overnight gaps count) or **Open (within the bar)**
  (the bar's own move, gaps left out). Both choices are saved on the drawing.
- **What it shows:**
  - the first and last bar and their number;
  - a histogram of the returns with a normal curve of the same mean and spread, drawn for comparison only (it is
    not a test);
  - the number of returns, the mean, the standard deviation (of the sample), the smallest and largest return;
  - the mean and the volatility annualised, with the bars a year they use;
  - **Curvature**: the same table for the change of the return from one bar to the next.
- **How to use it:** draw one range over a calm stretch and one over a wild one, select each in turn, and
  compare the spreads and the extremes against the normal curve.
- **Seasonality** (below, with or without a range): the symbol's whole daily history cut three ways, **Month**,
  **Weekday** and **Turn of month** (the last trading day of a month and the first 3 of the next, against the rest
  of the month). Each row has the mean daily return, the share of days up, N, the 95 % interval of the mean and
  the p of its difference from the rest of its cut, adjusted by Holm over all the cells together; a row with
  Holm's p under 0.05 is marked. It uses the Returns choice (log without a range), ADJ and the replay cursor, and
  leaves out the first and last calendar month. A cell with fewer than 30 days shows no interval or p.
  [Seasonality](learn:seasonality) explains the test.

What it does not tell you:
- The annualised figures multiply by the number of bars a year that the chart's loaded history implies; scaling
  the volatility by the square root of that number holds only for independent returns. On a short range they are
  rough.
- A range is a sample you picked: a spread measured on it says nothing about the next range.
- On a Heikin Ashi chart the bars are averages, not prices, and the tab says so; switch to candles for real
  returns.
- A marked seasonality cell is a pattern of the past: it can vanish, and it says nothing of its size after costs.

### Forecast

What it is for: a forecast of the next bars' open, high, low and close, as a range of outcomes rather than a
single line, and how well that kind of forecast has done on this symbol before.

- **Show on chart:** draws the forecast after the last bar (the same as **Forecast (next bars)** in the Structure
  menu): per bar ahead the median candle, whiskers to the 90 % high and 10 % low, and the 50, 80 and 95 % bands of
  the close.
- **Bars ahead:** how many bars to forecast, 1 to 20 (5 at first).
- **Model:** **C: Ridge + HAR** (the default: the size of the coming bars from a regression of the recent bars'
  ranges, the rest by ridge regression) or **A: OLS** (plain least squares).
- **Auto-tune** (on at first): picks the history window, the ridge strength and the number of past bars that
  forecast best one bar ahead, on earlier bars than those the validation scores. Turned off, three fields appear:
  **Window** (bars of history to learn from, 0 for all, at least 60), **Ridge** (model C) and **Past bars** (1 to
  10).
- During a replay, **Forecast from here** re-forecasts from the replay's bar; after a right-click **Forecast from
  this bar**, the tab forecasts from that past bar and **Back to the last bar** returns.
- **What it shows:**
  - the verdict: the median close at the last bar ahead, its 80 % range and **P(up)**, the share of the scenarios
    in which the close ends above today's;
  - **Forecast per bar ahead**: the median close, the 80 % range, P(up) and the expected range of each bar;
  - **Forecast vs actual**, for a forecast from a past bar: where each actual close fell in the bands;
  - **Validation out of sample**: the same forecast made at each of the last 500 bars from its own past only,
    scored against a **naive** forecast (the history's distribution, without any input): the loss against naive
    (lower is better), how often the close fell inside the 50, 80 and 95 % bands, the $R^2$ of the return against
    a zero-return guess, and the share of directions right; then the calibration charts. Its own **Bars ahead**
    picks which of the forecast's bars ahead these scores are for (1 at first).
- **How to use it:** read the 80 % range rather than the median, then open the validation at the same number of
  bars ahead: a band is worth what its coverage was. Right-click an older bar, **Forecast from this bar**, to see a
  past forecast against what followed.
- **How the bands are made:** the model's past errors, added to today's forecast: each error rebuilds a whole
  candle, and the bands are quantiles of those candles. No normal distribution is assumed.

What it does not tell you:
- The bands assume the model is right and that the coming errors look like the past ones. Check them against the
  validation: if the close fell inside the 80 % band much less than 80 % of the time, they are too narrow.
- A P(up) a little above 50 % is not a signal, and a probability is not an edge: the expected move can be tiny.
- A move bigger than any in the history window, or a regime the window did not contain, is not in the bands.
- Trying settings by hand until the validation looks good is itself overfitting.
- More in [Forecasting](learn:forecasting) and [Forecast: P(up)](learn:forecast-probability).

### Volatility

What it is for: how much the price is moving now compared with its own history, over a week, a month, a quarter
and longer, with a forecast of the coming volatility and the record of quiet periods ("squeezes") that were
followed by bigger moves.

- **Estimator:** how a bar's volatility is measured: **Yang-Zhang** (the default: the gap, the body and the range
  together), **Close to close**, **Parkinson** (the high-low range), **Garman-Klass**, **Rogers-Satchell**, or
  **Realized (5m bars)** (from the day's 5-minute bars; daily charts of symbols that have them).
- **Units:** **% a year** (the default) or **% a bar**.
- **Squeeze over:** the horizon of the squeeze, the shares and the scores: **Week**, **Month** (the default) or
  **Quarter**.
- **Rank ≤:** a squeeze is a volatility whose rank among the last year is at most this percentile (10 at first).
- **Expansion ×:** an expansion is the next period's volatility at least this many times today's (1.5 at first).
- **What it shows:**
  - the verdict: the volatility now, its approximate 95 % interval, its rank, and whether it is in a squeeze;
  - **the cone**: for each horizon, the range of the history's volatility (its percentiles), today's value and its
    rank in that range;
  - **HAR** (or **HAR-RV** with Realized): a forecast of the volatility of the next period from that of the last
    1, 5 and 22 bars (days, with Realized), with its 10 to 90 % range and how often the 80 % range held in a
    walk-forward check; a `—` when the history has fewer than 30 independent outcomes;
  - **the squeeze**: how often, in the past, a squeeze was followed by an expansion, against how often any bar
    was, with a 95 % interval; and the size of the move after;
  - **where the variance comes from**: the share of the overnight gaps and of the falling bars;
  - **which estimator forecasts best** on this symbol (the QLIKE score: lower is better).
- **How to use it:** compare today's rank in the cone across the horizons (a quiet week inside a wild quarter, say),
  and read the squeeze's odds against the base rate next to them, not alone.

What it does not tell you:
- Volatility has no direction: a squeeze that expands can break either way.
- The squeeze odds are counted over the same history they describe, with no later bars held out, and overlapping
  windows make the evidence weaker than the count of bars suggests.
- "% a year" multiplies by the square root of the bars a year, which assumes independent returns.
- More in [Historical volatility](learn:historical-volatility) and [Realized volatility](learn:realized-volatility).

### Regime

What it is for: whether, over the last year, the returns trended (a move tended to be followed by one the same
way), mean-reverted (a move tended to be undone) or showed no memory, with a test of significance; and whether
common rules did better in the regime they suit.

- No controls: it follows the chart's symbol, interval, ADJ and replay.
- **What it shows:**
  - the verdict: **Trending**, **Random** or **Mean-reverting**, and **calm** or **wild** (the month's volatility
    above or below its median of the year). The label is **Trending** or **Mean-reverting** only when the
    bootstrap p-value is below 0.05; otherwise **Random**;
  - the variance ratios over 2, 4, 8 and 16 bars and their z-statistics, and the p-value of the largest by a wild
    bootstrap (999 resamples that keep each return's size and destroy its order);
  - the Hurst exponent of the year against the range it takes on shuffled returns, and the generalised Hurst
    exponents;
  - **Regime map**: the share of the history's bars in each regime, calm or wild, by the rolling test the chart's
    Market Regime tint uses (marked **(now)**);
  - **Did the rules work in their regime?**: four long rules (an EMA cross, a close above or below a Bollinger
    band, RSI below 30) and the average 10-bar return after their signals in each regime, against all the bars of
    that regime.
- **How to use it:** read the p-value before the label, then the map's **(now)** cell; check the rule table only
  when the label is not Random, and only for the rules of that regime.

What it does not tell you:
- "Random" means no evidence at 5 %, not proof of a random walk: a year of bars detects only fairly strong
  memory.
- A regime ends without notice; the rolling map's labels overlap, so one false alarm lasts weeks.
- The rule study is in the past and without costs.
- More in [Market regime](learn:market-regime).

### Risk

![The Risk tab: VaR and ES by four methods, and their backtests](img/risk.png)

What it is for: how large a loss is unusual for a position in this symbol over the next bar, a week or a month:
**Value at Risk (VaR)**, the loss exceeded only (100 − confidence) % of the time, and **Expected Shortfall
(ES)**, the average loss in those cases. Each is computed by four methods and checked against the past.

- **Position:** the money in the position, in the symbol's currency (10,000 at first); only multiplies the ES into
  **ES on the position** ("on $10,000.00: $587.96").
- **Volatility by:** the volatility the returns are scaled by: **Yang-Zhang, a month** (the default), **Realized
  (5m bars), a month**, or **HAR-RV forecast, the next day** (the last two need daily bars and the symbol's
  5-minute bars).
- **Side:** **Long (a fall)** (the loss of owning it) or **Short (a rise)**.
- **Horizon:** **Next bar** (the default), **Week** or **Month**.
- **Confidence:** 90, 95 or **99 %** (the default).
- **Save as my default:** the tab opens on this position, side and confidence from now on (the horizon and the
  volatility are not kept); they are listed in [Settings › My defaults](learn:guide-settings#my-defaults).
  **Reset to app default** forgets them and puts 10,000, Long and 99 % back.
- **How it is computed:** every past move over the horizon (the real moves, overlapping, not one bar scaled up by
  $\sqrt h$) is divided by the volatility at its start; the loss quantile of those scaled moves is found by
  each method, then multiplied by today's volatility:
  - **Normal:** from their mean and standard deviation, as if they were normal;
  - **Cornish-Fisher:** the normal quantile corrected for their skew and fat tails;
  - **FHS** (filtered historical simulation): the empirical quantile, which cannot exceed the worst loss seen;
  - **EVT:** a Pareto tail fitted to the largest 10 %, which extrapolates beyond it.
- **What it shows:**
  - the verdict, always by FHS: the VaR in %, the ES and the ES on the position;
  - a table of VaR, ES and ES on the position (in the symbol's currency) for each method;
  - **the backtests** (on the next bar only, over the last 1,000 bars, each from its own past): the breaches
    against the number expected, Kupiec's p-value (too many or too few), Christoffersen's (breaches in clusters)
    and an ES test; a p-value below 0.05 rejects the method on this history;
  - **the tail**: the fitted tail index, fat (a power law) or bounded.
- **How to use it:** pick the side and horizon of the position, read the methods side by side (a wide spread
  between Normal and EVT means fat tails), and trust a method more when its backtest is not rejected.

What it does not tell you:
- VaR is not the worst case: at 99 % it is exceeded one bar in a hundred, by an amount ES only averages.
- A history without a crash cannot show one; FHS never goes beyond the worst loss in it.
- Only the next bar is backtested: the week and month figures rest on overlapping moves and are the least
  certain.
- A stop order does not cap the loss at the stop: gaps go through it.
- More in [Value at Risk](learn:value-at-risk).

### Trade plan

![The Trade plan tab with a plan drawn on the chart](img/trade-plan.png)

What it is for: given an entry, a target and a stop you draw, how often, in this symbol's past, the price reached
the target before the stop within the holding time, and what that was worth on average.

- **Pick the Trade plan tool** (before there is a plan): selects the Trade plan tool. Click the entry, the target
  (its time sets the holding time, in bars) and the stop; a target above the entry makes it long, below it short.
  An entry away from the close is an order that fills only if the price reaches it.
- **Account** and **Risk %**: the size that risks that share of the account to the stop, in shares. Saved on the
  drawing; they do not change the chances.
- **Volatility by:** as in the Risk tab.
- **Alert my plan:** three alerts in one click, dated to the plan's day (the entry's trading day, or today's or the
  next one when it has passed): the stop, the target (their directions from the drawing's side) and flat-by, 5
  minutes before the close or your flat-by time ([Settings › Day trading](learn:guide-settings#day-trading)). All or
  none: over the 100 alerts it says how many to delete. See [Alerts](learn:guide-chart#alerts).

  ![Alert my plan from the desk's Alerts step: the stop and the target armed](img/alert-my-plan.png)

- **Same time of day** (intraday bars of a symbol on the NYSE's hours, or a coin): instead of every past stretch, only
  the stretches that started within ± k bars of the entry's place in its session (± 2 at first, [Day
  trading](learn:guide-settings#day-trading)), each closed at its session's **flat-by**: the exchange's close, an
  early close included, or a time of your own. The holding time is the earlier of the box's width and the flat-by. The
  table then sets **All history** beside the recent window (the Day trading recent window, 60 days at first) and adds
  **Still open at flat-by** (closed there, wherever the price was) and the **price at flat-by** of those paths (5 %,
  median, 95 %); the heat map follows. The calibration stays the plain plan's. With too few past paths at that time of
  day it says so: widen ± k.
- **Exit rules:** **Stop rule** sets the stop from **Opening range: mid** or **low (long) / high (short)** (intraday
  only; the range's minutes are the History tab's), **% from the entry** (**Stop distance %**, 1 % at first), **K ×
  ATR(14)** (2 at first) or **From history (MAE/MFE)**: the stop beyond the winners' MAE and the target at the
  firings' MFE, at the percentiles of Day trading (90 and 50 at first), read from the History tab's last **Run** of
  this drawing (in-sample; move the entry and it asks for a new Run). The other rules offer a target as **Target (R)**
  (2 at first). The stop is rounded away from the entry to the symbol's tick, the target to the nearest tick. **Apply
  to the drawing** moves the drawing's target and stop once; it is off while a check refuses the plan, each refusal
  with its fix: a stop or a target on the wrong side, a target the last close already passed, a stop inside the spread
  at that time of day (closer than 3 spreads at first; "not checked" without a spread table or on daily bars), an
  entry at or after flat-by (checked on the NYSE's hours and a coin's days), an opening range still forming.
  **Manual** keeps the drawing as it is, and **Save as my default** keeps the rule and its numbers. A plan, not a
  guarantee: a gap opens past the stop and fills beyond it.
- **Earnings:** whether the symbol's next report, as entered in the [News tab](learn:guide-indicators-and-analysis#news), falls between the entry and
  the end of the plan (its last bar, or flat-by with **Same time of day**): **Earnings** when it does, **Unknown**
  with no date entered; a warning, never a block. Nothing for an ETF, a coin, a future or an index.
- **How it is computed:** every past stretch of the same number of bars, rescaled from the volatility at its start
  to today's, is replayed against your levels: did it fill, which level did it touch first, and where did it end.
  No random draws: the same history always gives the same answer. A bar that touched both levels is split by the
  chance a random walk would reach the target first.
- **What it shows:**
  - the verdict: the **expected R** (the average result in units of the risk to the stop) and the chances of the
    target and the stop first;
  - **What happened**, for a plan drawn in the past: the actual outcome;
  - **Chances**: entry filled, target first (with its bounds by the order inside a bar), stop first, neither, the
    mean bars to the exit, the expected result, the loss when stopped (beyond −1 R when gaps skipped the stop),
    the Kelly fraction ("0 (no edge)" when the average is not positive) and the **Brownian reference** (the
    chance of the target first for a random walk with the history's drift);
  - **Expected R by distance**: the same average for other stop and target distances, the drawn plan outlined;
  - **Calibration out of sample**: how close the chance of the target was to the frequency on later bars.
- **How to use it:** drag the target or the stop and watch the expected R and the heat map; a plan whose nearby
  cells are all negative has no edge in this history, wherever the levels are put.

What it does not tell you:
- The average carries no interval, and overlapping stretches are far fewer independent outcomes than their count.
- The drift is the history's: a symbol that rose for years makes long plans look good.
- No commissions or slippage, apart from the gaps; an intraday plan's stretches run across nights.
- The size is computed to the stop price; a gap can lose more.
- Same time of day reads fewer, overlapping paths: the recent window more so.
- More in [Trade plan](learn:trade-plan) and [Position sizing](learn:position-sizing).

### Setup history

![The Trade plan's History tab after a Run](img/setup-history.png)

The Trade plan tab has five tabs, **Plan** (above), **History**, **Check**, **Odds** and **Journal** (below). History asks whether a setup that fired in the
past paid when traded to this drawing's target, stop and holding time, after costs, and whether it paid more than
any bar at random. Nothing runs until **Run**.

- **Setup:** **Opening-range breakout** (intraday bars only: the first close beyond the first N minutes' range, with
  **Opening range (minutes)**), **Close crosses a level** (with **Level**, the drawing's entry at first) or **A
  strategy's entries** (with **Strategy**: a saved strategy or a Python file; its exits are ignored). The drawing
  decides the side.
- **Commission %**, **Slippage (bps)** and **Spread** (**Paid (trades)**, **Quoted (bid-ask)** or **Off**): the
  backtest engine's costs on both fills. The spread is the symbol's measured one, intraday only; when its table is
  not ready the tab says it was not charged.
- **Save as my default** and **Reset to app default:** the setup and the costs, as in
  [My defaults](learn:guide-settings#my-defaults).
- **Run:** plays every past firing up to the drawing's entry: in at the next bar's open, out at the target, the
  stop, the holding time's close (intraday also the session's close), a gap at its open. A firing counts only after
  the previous one exited. Each new configuration you run on the symbol is counted, and the interval widens with the
  count; the same one run again counts once.
- **What it shows:**
  - the verdict on **net** R: the hit rate (targets of the firings that reached a level), the **break-even** it has
    to beat after costs, its interval at the confidence of [Day trading](learn:guide-settings#day-trading) and the
    distance in points ("near", "above", "well above");
  - a warning when many firings hit neither level, and the spread's note;
  - **the setup against a random bar:** all the history, the recent window, every eligible bar and the recent bars,
    with the hit rate, the break-even and R **gross** and **net** side by side; the bars that touched both levels,
    split by the bridge;
  - folded: the mean net R and the lift in each **regime and volatility** cell (enough firings only), the
    **adverse and favourable excursions** (MAE and MFE quartiles, in R) and **the last firings**;
  - the firings that could not enter and the **survivorship** note.
- **How to use it:** a setup whose interval lies above its break-even and whose lift over the random bar is positive
  has paid here; change the costs to your broker's and see how much of it was left.

What it does not tell you:
- The symbols are today's: their past leaves out the companies that fell away (survivorship).
- A strategy runs with its parameters' defaults; a short's borrow is not charged.
- More in [Setup history](learn:setup-history).

### Check

![The Trade plan's Check tab: the pre-trade check above the limits](img/size-check.png)

The third tab of the Trade plan, **Check**, sizes the drawing under your limits and checks it before an
entry. Paper only: ChartLab sends no order anywhere.

- **Account:** **Settings** (the account of [Day trading](learn:guide-settings#day-trading)) or one of your paper
  accounts, read at its last run (its dollars, cash and positions), never changed.
- **Enter now, at the market:** sizes at the newest price (IEX's live minute, else the newest cached bar) when it is
  younger than the oldest price allowed, the worse of it and the drawing's entry for the side. Off, or during a
  replay, the drawing's entry is a resting order and keeps its price.
- **What it shows:**
  - the size in one line, its loss at the stop ("a plan, not a guarantee") and the limit that binds; the last price
    with where it came from and how old it is;
  - **Pre-trade check:** **PASS** or **BLOCK**, then every reason (**Blocks** or **Warning**) with its **Fix**:
    the stop's side, the max loss, reward to risk, today's risk and trades, the entry window, a second entry on the
    same symbol and side (a paper trade closed today is none), a stale price, Kelly, the evidence ladder, correlated positions, and earnings inside the
    trade (a warning only; unknown with no date). The other side of a
    position a paper account holds is an exit, only warned. Beside it, today's risk at the stops and what
    correlates with it;
  - **Add to today's entries** (a ticket that passed only), then **Add it** or **Cancel**: add it once you took it,
    so the check counts it in today's risk, trades and duplicates;
  - the **limits** table: each limit's money and units, the binding one marked; the Kelly line from the History
    tab's last Run of this drawing (**Not computed** without one) and the share of firings that hit neither side,
    warned above your line in Settings › Day trading; a resting order (not **Enter now**) whose price the market
    has already passed gets a line: it would fill at once;
  - **How each limit is computed:** each limit's money as its parts (the % and the $ of the account, the cash and
    its buffer, Kelly's f and the mean loss, the ladder's cap), divided by the risk a unit or by the price, the
    units before and after whole units, and the binding one; then the stop at which the other kind of limit would
    bind (sized as the screen would after the stop moves: no History Run, so no Kelly and a thin ladder) and the
    stop at which reward to risk falls to your minimum;
  - **Every rule of the check:** every rule, the ones that passed too, with its state, its value, its threshold and
    the room left (negative: past it);
  - **Evidence:** thin, moderate or strong, with each criterion (firings, interval width, recent hit, PBO) against
    the two levels; thin evidence risks a quarter of the max loss.
- **Record decision:** **Your P(target before stop), %** (a whole percent, 1 to 99, required), **Units taken**
  (empty: the size above), a **Note** and its **tags** (any of **Setup**, **Mistake** and **Emotion**, ticked from
  the lists of Settings › Day trading › Journal tags), then **Record as entered** or **Record as skipped**. The server freezes
  the size, the check, the regime, the session and the Odds tab's last Run (only on the same drawing and last bar,
  with the drawing's entry on the last closed bar; else none, and why) with it; the line under the fields says which. Not during a Bar Replay. It goes to the
  **Journal** tab, never to today's entries.
- **Today's entries:** what you added, each with **Remove**.
- **Check a list:** **Add the drawing** (then change each row's **Symbol**, **Entry**, **Stop**, **Target** and
  **Weight**, or **Remove** it), a **Budget**, and **Check the list**: the budget is split by weight (the buffer off
  the top, each slice at most the position cap, a slice under the minimum dropped) and each row sized at its slice
  and checked in order, each passed one taken as filled (its risk and cash count for the next rows).
- On an agent's ticket, **Check against my limits** shows the same size and check for the model's order, on request
  (no Kelly, no ladder); the ticket's own numbers do not change.
- More in [Sizing a trade and the pre-trade check](learn:trade-sizing).

### Odds

![The Trade plan's Odds tab after a Run](img/odds.png)

The fourth tab of the Trade plan, **Odds**, puts one calibrated probability on the drawing: that its target comes
before its stop within its holding time. It stacks five sources, judges the result out of sample against the
plain base rate, and adds conformal ranges for the move over the holding time. A probability is information, not a
recommendation.

- **Meta-label model:** **None**, or a saved model whose meta-label (its walked chance to earn, from the
  [Meta-label filter](learn:meta-labeling) card) is one of the sources; a model not walked yet is left out, with
  the reason.
- The setup source is the **History** tab's form (its setup, level or strategy), shown under the fields.
- **Run:** labels every past bar by whether this drawing's target or stop (as multiples of the volatility) came
  first, refits weekly (intraday) or monthly (daily) on the earlier bars whose label was known an embargo before,
  and calibrates each refit on earlier windows only (isotonic, or Platt with few points; Settings › Day trading ›
  Probabilities).
- **What it shows:**
  - the probability now, the break-even hit rate (before costs) and whether the combined model **beats the
    constant** (the base rate) by its Brier score out of sample, by a test at Settings › Probabilities' confidence
    (**Cannot tell yet** when it scored better but not surely, with the skill's lower bound); a model that does not
    is said so, and its number is the base rate's;
  - **Out of sample:** the Brier score (lower is better) of the combined model, of each source alone and of the
    constant, and beside each the constant's on the same bars and the skill, and the reliability diagram
    (calibrated forecast against the share that hit); each source's **p** (Diebold-Mariano: its Brier no better
    than the constant's) and **Among the sources**: **Beats the constant** or **Not shown better** at Settings ›
    Quant's false discovery rate, with its q-value ([Tests on a family](learn:multiple-testing));
  - **The sources now:** each one **Kept** (with its weights), **Weight 0: adds nothing** (removed because the model
    did as well without it), or **Left out** (why: intraday only, beyond the forecast's horizon, no model chosen),
    and the share of the refits that kept it;
  - **Why this probability:** each kept source's input now, standardised, its weight and their product, the
    intercept and the unknown flags, their sum (the log-odds), the probability before the calibration, the
    calibration step with its numbers, and the break-even;
  - **What would change the decision:** the log-odds at which p meets the break-even (a range when the break-even
    lies on a flat step of the isotonic map); each input alone, the rest held, where p meets it (a flag: p with it
    toggled); and the last bar's close and range (its wicks times k) searched in a stated range to a stated
    tolerance, the nearest flip below and above, or **None in the range** with no number. A what-if of the model,
    not a cause and not a recommendation (Settings › Day trading › What would change it);
  - **conformal ranges** of the move over the holding time, around the forecast (F1) and around zero, split and
    normalised by volatility, at the two coverages of Settings: the range now in % and in prices, and the coverage
    **measured** out of sample beside the stated one. Too few residuals: how many are missing, and no range.
- **How to use it:** read the probability against the break-even, and only when the model beats the constant; a
  range is right on average over many trades, not on each one.
- More in [Odds](learn:odds) and [Why: the terms and what would change the decision](learn:odds-why).

### Journal

![The Trade plan's Journal tab: your calibration beside DT11's](img/journal.png)

The fifth tab of the Trade plan, **Journal**, keeps the decisions recorded in **Check**, of every symbol,
and scores how sure you were against how often you were right. Paper only.

- **How sure against how often right:** two reliability diagrams, yours on every decision closed at the target or
  the stop, and DT11's on the decisions that hold its probability; the **Brier scores** of you, of you on DT11's
  decisions, of DT11 and of the constant (the share hit among the decisions known before each one); and each
  **forecast bin** with its count and the share that hit with its interval. Under the minimums of Settings › Day
  trading › Journal: **Not enough yet**, with no number.
- **Your rules:** the entered decisions that broke a rule (against a BLOCK, or more units than the size), the ones
  that kept them, and the skipped ones: target, stop, neither, not filled and open, the share of the target with its
  interval, and the mean R.
- **Lessons** (LP4, the picture below), above the decisions, on the entered decisions closed with an R (void, open and skipped ones are
  left out):
  - **By tag:** a table for each group (**Setup**, **Mistake**, **Emotion**): each tag's decisions, the share of
    the target first with its interval, the mean R and the total R ("what it cost"), against the decisions without
    it, and the **family test**: **worse** or **better** (with its q) only when the tag survives the false discovery
    rate test (Benjamini-Hochberg, or Yekutieli when chosen) across every tag at Settings › Quant's q; **not
    tested** when either side is under the minimum. Under **Decisions a tag needs** (Settings › Day trading › Journal): **too few**, no number. A click on
    a tag's name shows only its decisions below (again: all).
  - **Skipped, as if taken:** the skipped decisions in one line, apart from the rest.
  - **Mean R by weekday and hour of the decision:** in the exchange's clock (New York for American stocks), not the
    display's; a cell under the minimum says **too few**, uncoloured.
  - **Total R by day:** a month of days, the day each outcome closed in the exchange's clock, green or red;
    **Previous month** and **Next month** move it. A click on a day with a result shows only its decisions below;
    **Clear the day** shows all again. A click on any day opens its **note** under the month (again: closes it).
  - **Paper trades by strategy:** the paper accounts' closed trades, a strategy being its setup: the share won (an
    exit on the right side of its entry), the mean and total return against the other strategies, with their own
    family test. A trade two accounts made alike counts once.
  - No advice and no score: what happened, not what to do.

  ![The Journal tab's Lessons: a tag worse through the family test, the hours and a month](img/journal-lessons.png)

- **Decisions:** newest first, **Only** the chart's symbol when ticked; each with its time, its side, **Entered** or
  **Skipped**, your probability and DT11's, the outcome (**Open** until known, then **Target**, **Stop**,
  **Neither** or **Not filled**, with its R) and what was frozen with it. **Add a note** adds a line; **Void it**
  (with its reason) keeps it in the list and takes it out of the scores. Nothing recorded changes.
- **Tags:** a decision's tags show under it; **Edit tags** ticks or unticks them, **Save tags** keeps them (a void
  decision too). The **Tag** list above the decisions shows only those holding one tag (**Any tag**: all). A tag is
  a label beside the decision: adding or removing one changes none of its numbers or of the scores.
- **Day note:** a few lines of your own on a day (up to 2,000 characters), apart from the decisions: no number
  changes. The button beside the decisions opens the day picked on the calendar, else today's (your own clock);
  it is there before any decision too. **Save note** keeps it in `app.db` (so the backup holds it); saved empty, the
  note is deleted. Text not saved yet is still there after another day and back, while the app is open. A day with a
  note has a small dot on the calendar, its first line in the tooltip. **Open the day's page** shows
  [everything the app has of that day](learn:guide-chart#a-day).
- **Download CSV:** the decisions listed (after **Only**, **Tag** and a day of the lessons' calendar), each with
  its outcome and its tags by group, as a [CSV file](learn:guide-chart#csv-files); **Download CSV: day notes**,
  every note (day, text, when saved) in a file of its own.
- The outcome is DT1's rule on the bars after the decision: an entry now at the next bar's open, a resting order
  when a bar reaches it; joined once.
- More in [The decision journal](learn:decision-journal).

### Equity compare

![The Equity compare tab with a day picked, its marks on the chart and the gain pane](img/equity-compare.png)

What it is for: "what if I had an ESPP, or RSUs, on this stock". Three people from the same day: a regular buyer
who paid the price, an ESPP buyer who paid the plan's price (the [ESPP Price](learn:espp-price) indicator's value
that day) and an RSU holder granted shares worth the 30-day mean before it, followed to the last bar, before and
after Israel's section 102 tax.

- **Pick on chart**: the next click on a bar sets the purchase (and grant) day; **Esc** or **Cancel** stops.
  **Purchase day** edits it; **Clear** removes the comparison from the chart. It is saved with the chart and its
  layout.
- The terms a chart's panel opens with the first time (the discount, the lookback, the two rates, the amount, the
  unit, net, and the Sweep's range, step, holding and metric) are [Settings › Equity](learn:guide-settings#equity)'s;
  **Save as my default** writes the panel's into it, **Reset to app default** puts the app's back in both. A chart
  that opened its panel, and a saved layout, keep their own.
- **The plan:** **Discount %**, **Lookback months** and **Source** (as the indicator's), **RSU source** for the
  30-day mean, and **24 months from**: the purchase (the Israeli trustee rule, the default) or the offering start
  (the US way; only the date moves).
- **The tax:** **Capital tax %** (25 % by default) and **Marginal tax %** (47 %). **From my salary** writes the
  marginal rate of this year's salary from Planner › Equity (off until a salary is set). Before the 24 months a
  gain is all work income at the marginal rate; from them the ESPP's discount (the RSU's grant value) is work
  income and the rest capital. A loss is offset at the capital rate.
- **RSU vests** with **Vests after months**: one lot vesting that many months after the grant; until then its line
  is dashed. **Same amount** with **Amount**: each person puts the same sum in (fractions of a share) instead of
  one share each; the % do not change.
- **Break-even return %**: the price above which the ESPP buyer earns that return on what they paid (a line on the
  chart, a step that drops on the 24 months' date when net). **RSU kept %**: the same for the RSU holder, as a
  share of the grant value. **Regular break-even** and **RSU break-even** add their lines.
- **Unit** ($ per share, %, or the annual %, from 30 days held) and **Gross or net** set the gain pane and its
  legend; **Regular line**, **ESPP line** and **RSU line** choose its lines. The gap between the ESPP and the
  regular buyer is tinted.
- **Add to chart** adds the ESPP Price indicator with the panel's terms and the RSU line on.
- **On the chart:** the **Buy** line, the lookback window shaded and the bar that set the price circled, the
  **Regular cost**, **ESPP cost** and **RSU grant value** levels from the purchase on, the **Break-even** line, the
  **Vest** day and the dashed **Capital track** (the 24 months' date). The gain pane below repeats the dates.
- **The card** at the bar under the crosshair (or the last): each person's cost, value, gross and net in money and
  %, the annual net %, the days held, the tax track with its date, the ESPP's lead over the regular buyer and the
  break-even price.

**The Sweep tab** asks the same question over many days at once: was the day picked lucky, or does the ESPP win
whenever it is bought? **Compare** and **Sweep** at the top switch between the two; the sweep keeps the Compare
tab's terms (the plan, the tax, the vesting, the amount) and steps one or two of them over a range, always on the
daily bars.

![The Sweep tab's results under the chart: the statistics, the histogram and a heatmap](img/equity-sweep.png)

- **Metric**: what each case gives, net: the ESPP's lead over the regular buyer in % (the default), the RSU's lead
  in money on the same amount, one person's net %, annual net % or net gain, or **Who comes out ahead**.
- **Sweep** and **And**: the first parameter and an optional second (**Nothing else**). **Purchase day** (from the
  **From** and **To** days, both empty = the last 5 years (**Sweep months back** of Settings › Equity, 60 months), every **Step** trading days, calendar days or months by
  the **unit**), **Holding (months)** (1 to 48 by 1), **Sale day**, **Marginal tax** (31 % to 50 %) and
  **Vesting (months)** (only for the RSU metrics).
- **Sell**: **After months** with **Held months** (24 by default), or **On one day** with **Sale day**, unless the
  holding or the sale day is swept. The sale is the first bar at or after that date. Without the purchase day
  swept, the Compare tab's purchase day is used.
- **Stock**: when Planner › Equity names two different employer stocks (the ESPP's and the RSU's), either can be
  swept instead of the chart's.
- **Run sweep** runs it in the background (the top bar's chip, **Cancel** stops it); **Show results** opens the
  last results again. A case that cannot be computed (no sale bar yet, no grant value, the RSU not vested by the
  sale) is counted as skipped, not shown. At most 20,000 cases.
- **The results** open under the chart, where the backtest's do (either one opening closes the other): the median,
  mean, P10, P90 and the share above 0, the **Best** and **Worst** cases, and a histogram whose bars list their
  cases. One parameter draws the metric against it; two draw a heatmap, the cases above 0 in blue and below it in
  orange. The arrow keys move over either and **Enter** (or a click) shows that case: the Compare tab at its
  purchase day, a **Sale** line on the chart, and the card read at the sale. When the settings change after a
  run, the results say so; **×** closes them.
- **Overlap**: purchases a week apart held 24 months share almost all of their holding, so 500 cases are not 500
  independent results; the panel says about how many purchases have holding periods that do not overlap.

What it does not tell you:
- The tax rules were read in official documents on 26 December 2026; the card is still an estimate, not tax advice.
- No exchange rate: money is in the symbol's currency, and the cost is not linked to the CPI (the Planner's **Cost
  linked to** is for the plans). No commissions, dividends or the US tax.
- The sweep's past is one stock's history: a share that rose for 5 years makes every purchase look good.
- The comparison reads the real bars (ADJ as the chart); on a Heikin Ashi chart the indicator that **Add to chart**
  adds reads the chart's bars, as every indicator does, so its line can differ from the panel's costs.
- An interval without the lookback's months of bars cannot compare: pick a longer interval.

### Phase plane

![The Phase plane tab: RSI across and the price's distance from its SMA 20 up, the region where the rule is true shaded, the last 30 bars as a trail, and the condition held under it](img/phase-plane.png)

What it is for: where two numbers of a rule stand together, and which way they go. RSI is across and ADX is up, say;
the shaded region is where the rule is true, and the trail shows whether the last bars came nearer to it.

- **Open it:** **Show phase plane** (under **More tabs**), or the scatter button beside a rule: on a row of the
  [Watch board](learn:guide-chart#the-watch-board) (on that symbol), on a watcher in Alerts › **Watchers**, or beside an
  **Expression** indicator's name on the chart. A Python strategy's watcher has no rows, so its button is off.
- **Show:** **Any two numbers**, one of your watchers, or an Expression on the chart. It is on the chart's symbol. A
  watcher is read on its own bars, whatever the chart shows; the title over the plot names them.
- **Any two numbers:** **Start from** has four pairs, each with a condition to change. **Across** and **Up** are any numbers
  of the [expression language](learn:guide-chart#expressions), and **True where (optional)** is the condition to shade;
  empty, nothing is shaded.
- **A rule's numbers:** **Across** and **Up** choose among the numbers the rule compares; picking the one of the other axis
  exchanges them. A condition with two sides that move gives one number, their distance (**Price vs SMA 20**, in %), and
  its threshold is 0. A rule that compares one number shows it against its own change over 5 bars.
- **Trail:** the last **10**, **30** (the default), **60** or **120 bars** joined by a line that fades backwards. The ring at its
  end is the last closed bar.
- **The points** are the last 250 bars: a filled one is a bar on which the rule was true, a broken ring one on which it was
  undecided (a number of it was still missing). The dashed lines are the thresholds. Point at the plot to read the nearest bar above it: its day, its two numbers (→ across, ↑ up) and
  whether the rule was true.
- **The shaded region** is where the rule would be true on the last bar if these two numbers were there and everything
  else stayed as it is. The conditions that stayed are listed under **Held as on the last bar**, and a number that was
  kept is told with its value. When nothing is shaded, the condition that prevents it is marked **blocks**.
- **How to use it:** look for the trail heading into the region, and at how fast; then read the list under the picture
  for what else must hold. [Replay](learn:guide-chart#bar-replay) moves the trail with the chart; a fast replay
  over a long history of minute bars may pass over some of its bars.

What it does not tell you:
- The region belongs to the last bar. An earlier bar may be true outside it, or not true inside it, because its other
  conditions were not today's.
- It is where the rule is true, not where its watcher fires: the re-arm, the cooldown and "held for" are in
  [the Logic analyzer](learn:guide-chart#the-logic-analyzer).
- A trail that points at the region is no forecast: an indicator can turn back before its threshold.
- `then`, `within` and `held` look back over earlier bars, so they are always held; a cross has a region only when the bar
  before was on the other side.

### Schematic

![The Schematic tab: a watcher's rule as gates and wires, prices and indicators on the left, their comparisons, an OR gate and an at least 2 of 3 block, and the AND gate of the whole rule on the right, every wire with its value on the last bar](img/schematic.png)

What it is for: seeing how a rule is put together, and which of its parts is true on a bar. The rule is drawn as a
logic circuit: prices and indicators come in on the left, the result comes out on the right.

- **Open it:** **Show schematic** (under **More tabs**), or the circuit button beside a rule: on a row of the
  [Watch board](learn:guide-chart#the-watch-board) (on that symbol), on a watcher in Alerts › **Watchers**, or beside an
  **Expression** indicator's name on the chart. A Python strategy's watcher has no rows, so its button is off.
- **Rule:** one of your watchers, or an Expression on the chart. It is on the chart's symbol.
- **The blocks:** AND is flat at the back, OR is curved, XOR has a second line behind it, NOT is a triangle with a small
  circle. Everything else is a box with its name: a comparison, an indicator, `at least 2 of 3`, a `latch` with its pins
  S, R and Q. A number written in the rule stands at the pin it goes into. A part that the rule reads twice is one
  block, and its wire splits at a dot.
- **The values** are those of the bar under the chart's crosshair, else of the last bar; the date over the drawing says
  which. **1** and green is true, **0** is not true, **x** and a dashed red wire is undecided: a value it needs is missing.
  A price or an indicator has its number in its box. In a [Replay](learn:guide-chart#bar-replay) the last bar is the replay's.
- **On another interval** than the chart's the values are of the rule's last closed bar, and a button shows its bars.
- **Click a block** to mark its part of the text under the drawing, or a part of the text to mark its block; the line
  between them tells its value. With the keyboard: Tab to the drawing, then the arrows: left and right along the wires,
  up and down in a column.
- **Fold:** the **−** on the marked block folds what goes into it into one box, and **+5** opens a folded one (5 is how many
  parts it hides). A saved expression (`$name`) starts folded, and so do the deep parts of a rule of more than about 30
  blocks.
- **Zoom:** the two magnifiers; **Fit the schematic** goes back to the panel's width. Drag the drawing to move it.
- **Change it:** **Edit rule** opens the [full editor](learn:guide-chart#expressions) on the chart's expression, where the
  same drawing is under the text and can be changed: blocks are added, connected and removed. The chart changes at
  **Use expression**. For a watcher the button is **Edit a copy**
  ([Watchers](learn:guide-chart#watchers)): the pen beside an expression in one of its rows opens the same editor.
- **How to use it:** when a rule did not fire, put the crosshair on that bar and follow the wires back from the result: the
  first gate whose inputs are not what you meant is where to look.

![The Schematic tab of a state machine: four states one under another with the arrows between them, the state it is in with a thick frame, the number of times each row moved it, and the table of how often each state was reached; its states are a lane under the chart](img/schematic-machine.png)

**A [state machine](learn:guide-chart#state-machines)** (LK15) is drawn as its states:

- **Where it is:** the state after the bar under the crosshair closed (else the last closed bar) has a thick frame, with how
  long it has been there and the bars left to its time limit. On a bar that moved it, the line over the drawing says from
  where and by what (**Entered on this bar from Breakout, by row 1**), and that row and its arrow are marked. What it remembers stands
  beside each `@name`. The bar still forming moves nothing yet.
- **How often:** the number beside a row is how many times it moved the machine, over the closed bars ChartLab has of the
  symbol (the newest 200,000), or up to a replay's bar. The table has, for each state, the times it was entered, the share of the
  bars in it, and its median and longest stay; Idle's are the times the machine went back to it. **Click a line** to read it whole
  under the drawing. Look at the count before you believe a state late in the story: 160 starts may end in 12 of it.
- **What followed:** **Measure what followed** asks how the price moved after each state was entered, as the
  [Event study](learn:guide-research#events) does: in at the next bar's open, out at the close so many bars on (**After**; the
  list is Settings › Quant's), net of the backtests' costs, on the **Side** you pick. Beside it stand every other bar's mean (**All bars**), the
  **Edge** over it with its 95 % range, and **q**. A state with fewer cases than Settings › Quant's minimum says **Too few** and
  no number. A case whose bars overlap the one before is not counted, nor on intraday bars one in its session's last 15 minutes,
  so there may be fewer cases than entries. A watcher that reads the extended hours is entered in them too, at the spread that
  Settings › Notifications assumes: ChartLab measures spreads in the regular hours only.
- **Symbols:** a watcher of a watchlist or a universe can be measured on all of its symbols together: a few cases on each become
  enough. The counts of all of them stand above the answer, with how many are in each state now. The chart may move to another
  symbol while it measures.
- **Every measure is a trial:** each state and horizon is counted among the conditions tried on that set, with the Event
  study's own. Change the machine and measure again often enough, and one version looks good by luck.
- **Edit a copy** opens the same drawing in Create watcher, where it can be changed.

What it does not tell you:
- What followed a state is not a backtest: it has no stop, no target and no size.
- A rule that is true is not yet an alert: the re-arm and the cooldown are in
  [the Logic analyzer](learn:guide-chart#the-logic-analyzer), which also shows the bars before this one.
- A block that remembers (`latch`, `then`, `within`) can be true while everything that goes into it now is not: its value
  comes from earlier bars.
- The drawing is a view. To change the rule, edit its text or its rows.

### News

What it is for: whether this symbol's days with unusually many headlines were followed by bigger moves than its
other days, and the headlines themselves. US stocks and ETFs only, from Alpaca's news feed (Benzinga), with Alpaca
keys.

![The News tab before a trade: tags, New since you looked, the day's move and the earnings date](img/news.png)

- A click on a bar while the tab is open (or under a news mark on the chart) lists that bar's headlines; **Show
  the latest** goes back to the newest.
- **Next earnings** (a stock only): the date of its next report and **When** (**Time unknown**, **Before the
  open**, **After the close**), entered by hand (ChartLab has no source for it); **Save date**, and **Clear date**
  once one is saved. The Trade plan warns when a plan holds it. Under it, the earnings headlines of the last days.
- **Mark all seen (N new):** clears the **New** marks: the headlines that came since the tab last opened on this
  symbol (within the last 7 days). The time is kept in ChartLab's database, so it survives a restart.
- **Unusual:** a day with at least 3 headlines and at least 3 times the median of the 60 days before.
- **What it shows:**
  - the verdict: the average size of the move, net of SPY's, on the day after an unusual news day against on
    other days, with a 95 % interval: **Bigger moves**, **Smaller moves** or **No evidence**;
  - **Around N unusual news days**: from 5 days before to 10 after, the average size and direction of the move net
    of SPY;
  - **Latest headlines** (or the picked bar's): the count against the usual, an **Unusual** tag, and each headline
    with its source and time, its day's move from yesterday's close (unadjusted; with its age while the market is
    open), **MOVING** at 3 % or more either way, and its keyword tags (earnings, analyst, legal, deal, capital,
    people, risk, halt, regulatory, macro; which ones in Settings › Day trading › News).
- The study is always on daily, dividend-adjusted bars, whatever the chart shows.
- **How to use it:** turn on **News marks** in the chart's legend, click a marked bar to read why it was busy, and
  use the study to see whether such days usually moved this symbol more.

What it does not tell you:
- It counts headlines; it does not read them: no direction, no sentiment.
- Few events make wide intervals, and the interval ignores the uncertainty of the other days.
- One source, which covers large companies more.
- A tag is a keyword rule, not a reading: a headline is information, not a recommendation.
- More in [News](learn:news) and [News before the trade](learn:news-before-the-trade).
