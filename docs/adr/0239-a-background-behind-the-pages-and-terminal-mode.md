# ADR 0239 — A background behind Today and Markets, and Amber terminal's Terminal mode

- Status: Accepted (2026-12-23)
- Round: ER6 (`docs/DESIGN_PLAN.md`, Phase ER; Q1 and Q3); amends ADR 0015 (backgrounds only behind the chart) and
  `.ux-profile.md`, extends ADR 0229 (the themes). Two settings fields, no `app.db` change, no new dependency.

## Context
The UX profile kept chart backgrounds behind the chart canvas only (ADR 0015). Q1 asked whether Today and Markets,
pages of cards with gaps between them, may show one too; Q3 whether Amber terminal should be able to look like a
terminal, with monospace numbers and amber candles. The user answered yes to both, each as a switch of its own, off
at first (2026-12-23, every answer the recommendation).

## Decision
- **The page background** (Q1): Settings › Appearance › **Behind Today and Markets too** (`Appearance.page_backdrop`,
  false). `PageBackdrop` wraps each page's body in an isolated frame and lays Settings' chart background beneath its
  content, so the cards, opaque, cover it and only the gaps between them show it. Nothing changes inside a card, a
  table or a form; the few lines outside a card (Today's "Nothing new in: …", Markets' loading and downloading
  notes) sit on it, as their text does on the chart's.
  - Half the chart's strength (the layer at 0.5 opacity: about 6 % where the chart's are about 12 %); **My image** at
    most 6 % whatever its Dim (`min(0.5, 0.06 / (1 − dim))`).
  - The still kinds only (`PAGE_BACKDROPS`: Gradient, the four patterns, Topo lines and My image): Ghost and Regime
    follow a chart's bars, the Ticker runs under its volume, and Drifting candles and Aurora move, which nothing in a
    page's chrome does on its own. With another kind picked Settings says "This one is drawn behind the chart only",
    and the page has none. A chart's own background (ADR 0235) never reaches a page.
  - The frame is always there, so turning it on or off does not remount the page.
- **Terminal mode** (Q3): **Terminal mode** under the theme swatches (`Appearance.terminal_mode`, false), shown only
  while Amber terminal is the preset (picked by hand, or as Follow Windows' **At night**). It counts only while Amber
  terminal is on screen (`useTerminal`), and the root carries `data-terminal`.
  - **The numbers**: monospace, as Numbers font → Monospace, unless another numbers font was picked. The saved Numbers
    font is not changed.
  - **The candles** (the user's answer: the chart only): the price series and the volume take new theme keys,
    `candleUp`/`candleDown` (`--color-chart-up`/`--color-chart-down`: the gain and loss colours, but `#ffc04d` and
    `#8f6b2e` under `[data-theme='amber'][data-terminal]`). In the Candles type a rising candle's body is empty
    (`ChartDisplay.hollowUp`, the series' `upColor` transparent, its outline and wick bright) and a falling one filled
    dim; the other types differ by brightness only. The drifting candles background follows.
  - **What keeps its colours**: every gain or loss written as a number (the legend's change, tables, cards, the
    watchlist, Markets, Portfolio), and on the chart the position tool's zones and tags, the trades' markers and the
    strategy's signals: `ChartTheme.up`/`down` stay `--color-up`/`--color-down`, because in a number the colour is a
    sign beside the minus. The candle colours picked under Chart wait (their pickers greyed) and come back when it is
    off.
  - **The last price's line and axis label**: the library colours them with the body of the last bar in view, which
    an empty body no longer has, so `paintPriceLine` gives them that bar's outline colour while its body is empty,
    again whenever the view scrolls (one colour serves both, so scrolled back the line at the newest price takes the
    label's). The same fixes the Hollow candles type, whose rising body was always empty and so hid the label.

## Consequences
- The profile allows a background behind Today's and Markets' gaps, at half strength, still kinds only.
- The guide's Appearance section names both switches; `controls.json` lists the page background (walked) and Terminal
  mode (manual: it shows only on Amber terminal).
- `demo-er.spec.ts` steps 1889 to 1892: the page background between Markets' cards and not in them (pixels), a moving
  kind kept off the page with Settings' hint, Terminal mode's monospace numbers and amber candles with no green on
  the price pane (pixels), and Dark again.
- The look matrix shoots Markets and Today over each still background in Dark and Light, and Terminal mode's chart
  and Markets.
