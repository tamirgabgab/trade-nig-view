# Settings

The gear (**Settings**, in the top bar) holds how ChartLab looks and what it opens with: the theme, the chart's
time zone and colours, and **my defaults**, the values a form opens with that you saved yourself. Every change
applies as you make it.

![The Settings dialog](img/settings.png)

## Where the settings are kept

The settings are one document in `app.db`, so they are in the daily backup ([Backups](learn:guide-data#backups))
and survive a cleared browser; this browser keeps a copy, so the app opens in your theme at once and still works
when the backend is down. The first time, the settings this browser already had are moved in.

Two windows can change settings together: each keeps the fields it changed (the same field: the last one saved).
The background picture of **My image** stays in this browser only (it is large).

## Search, reset, export and import

- **Search settings:** type part of a setting's name; each match shows its name and section, and a click opens
  that section.
- **The sections**, down the left: **Appearance**, **Chart**, **My defaults**, **Storage** and **About** (↑ and ↓
  move between them). The header's `?` opens the section of this chapter that is shown.
- **Reset section** (Appearance and Chart): that section's settings back to the app's defaults. **Undo** in the
  message puts them back.
- **Reset all:** every setting back to the app's defaults, with **Undo**. My defaults are kept: each has its own
  **Delete**.
- **Export…:** saves `chartlab-settings.json`, the settings and my defaults (not your layouts, drawings or
  watchlists: those are in the `app.db` backup).
- **Import…** (**Import settings from a file**): reads such a file and applies it; a file that is not JSON, or a
  value out of range, is refused with the reason and nothing changes.

## Appearance

- **Theme:** **Dark**, **Light**, **Midnight**, **Graphite**, **Amber terminal**, **Paper**, each with a small
  preview of a chart in it. **Accent:** **Blue**, **Purple**, **Teal**, **Amber**. **Text size:** 100, 110 or
  125 %.
- **Chart background:** **Solid**, **Gradient**, **Topographic lines**, **Ghost history** (the symbol's weekly
  closes as a faint silhouette, cut at a replay's cursor), **My image** (a picture of yours, with **Dim** and
  **Blur**, kept in this browser and never uploaded), and three animated ones, **Drifting candles (animated)**,
  **Ticker tape (animated)** (the watchlist's prices) and **Aurora (animated)**, which pause when the tab is
  hidden or a replay plays and stand still when the system asks for reduced motion.
- **Symbol watermark:** the symbol and interval written large behind the bars (not on a grid's small charts). A
  synthetic symbol always says so.
- **Market pulse (tint by the latest change):** a faint green or red tint by the last change, against the
  previous bar's close (daily and longer) or the previous day's last close (intraday).
- **Watchlist heatmap:** the day's-change tiles under the watchlist.

## Chart

- **Time zone** of the time axis, the legend, the clock, replay and the calendars: **Asia/Jerusalem** at first,
  **Exchange (the symbol’s own)**, **UTC** or another city. Daily bars are dates and do not move.
- **Candles: Up** and **Down** colours; **Reset colors** returns to the theme's.
- **Last price line:** the dotted line and label at the last price.
- **Volume:** the volume histogram under the price. **Quiet volume (lower and fainter)** draws it in the bottom
  15 % instead of 20 %, fainter.

## My defaults

A form's **Save as my default** keeps its current values as the ones it opens with; **Reset to app default**
forgets them and puts the app's own back in the form. The app's defaults never change: yours are a layer above
them, checked against the same limits. This section lists what you saved, to read, change or **Delete** (with
**Undo**); with nothing saved it says where to start.

- **Risk tab** ([Risk](learn:guide-indicators-and-analysis#risk)): **Position**, **Side** and **Confidence**.

Later rounds add the other forms, the indicators and the drawing tools.

## Storage

The backups of `app.db` and `bars.db` ([Backups](learn:guide-data#backups)): the newest of each, how many are kept
and where, the second folder (`BACKUP_DIR`), a warning when the last one failed or is two days old, and **Back up
now**.

## About

The chart library's attribution: "TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.", a link to
**tradingview.com** and its licence (**Apache License, Version 2.0**). The charts draw no logo of their own; the
licence asks for this notice and the link where you can see them, here and as **Charts by TradingView** at the
bottom bar's right end (ADR 0101).
