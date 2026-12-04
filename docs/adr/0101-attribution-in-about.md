# ADR 0101 — The chart library's attribution in Settings › About, no logo on the charts

- Status: Accepted (2026-12-04). Supersedes ADR 0002's line "Keep `layout.attributionLogo: true`".

## Context
Every chart drew Lightweight Charts' TradingView logo at its bottom left: four in a 2×2 grid, over the bars of small
panes (`docs/UX_PLAN.md`, "The TradingView logo"). The user asked to remove it (2026-12-04) and approved moving the
attribution (question 1 of the plan). The library's licence (Apache 2.0, and its README's License section) requires
specifying TradingView as the product creator: the attribution notice from its NOTICE file and a link to
<https://www.tradingview.com/> on a page available to the users. The `attributionLogo` option is one way to satisfy
the link requirement, not the only one.

## Decision
- `layout.attributionLogo: false` in `ChartEngine`.
- **Settings › About** shows the notice "TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.", a
  link to <https://www.tradingview.com/> and the licence (Apache License, Version 2.0, linked), with the
  not-affiliated line (`components/AboutSettings.tsx`, the text in `components/attribution.ts`).
- The bottom bar ends with a quiet **Charts by TradingView** link to the same site (hidden when the chart is narrow,
  where About keeps it).
- A root `NOTICE` file carries the same notice and the tslib line from the library's licence section.
- CLAUDE.md §7 and the README say so; `ChartEngine.test.ts` checks the option is off.

## Consequences
- No logo over the bars, in any pane or grid size.
- The attribution stays visible in the app (About, the bottom bar) and in the repo (`NOTICE`, the README).
- Still no TradingView branding or assets: the link is plain text.

## Alternatives
- Keep the logo (the previous rule): rejected by the user.
- The attribution only in the README: the licence asks for it where the app's users see it. Rejected.
