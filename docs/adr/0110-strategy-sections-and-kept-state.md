# ADR 0110 — The Strategy tab in sections, its numbers once, and its state kept across a reload

- Status: Accepted (2026-12-05). Round UX8 of `docs/UX_PLAN.md` (U-4, U-10, V-16 in the Strategy tab). The layout,
  what a reload keeps and what goes behind "i" and "?" are the user's decisions of 2026-12-05 (`docs/UX_PLAN.md`,
  "Answers (before UX8)").

## Context
The Strategy tab, the app's main workflow, was one 320 px column 2,500–3,200 px tall: the profile and its facts,
Claude's box, the strategy, its backtest, Evaluate, the watchlist runs, Save, the research area, the leaderboard
and saved research, one under the other, the leaderboard at the bottom. A backtest's numbers showed twice (a table
in the sidebar and the results panel's strip and Performance tab), a reload lost the unsaved rules, the results and
the sidebar's tab, and the column carried long explanations (the leaderboard's method, the research area's split,
a script's command line, the disclaimer twice).

## Decision
- **Sections.** The tab is five sections, Build · Backtest · Evaluate · Leaderboard · Ideas, each a region named by
  its `h2`, whose button folds it (`aria-expanded`). A folded section stays mounted (`hidden`), so its fields keep
  what was typed. A sticky anchor menu (`nav` "Strategy sections") unfolds a section, scrolls to it and focuses its
  heading; the section in view is `aria-current`. Build and Backtest are open at first; the folds are kept.
  Build: profile, Describe, the strategy, its rules and size, signals, Save. Backtest: the run, its research, saved
  research. Evaluate: sweep, walk-forward, luck, Across the watchlist. Ideas: the research area and its cards.
- **Numbers once.** The sidebar's metrics table is gone: after a run the tab says it is done, with Open the
  results, Show trades and Research. The hindsight ceiling, the decision counts and the notes on bars, costs, size,
  spread, auctions, halts and the volatility forecast move to the results panel's Performance tab
  (`BacktestNotes`).
- **Kept across a reload** (`localStorage`). `strategyStore` persists the profile, the current strategy with its
  unsaved changes, whether signals are shown, the capital and the costs, the last backtest's query, whether the
  results panel is open and its run tab, the trades toggle and the folds; evaluations, watchlist runs and agent
  trades are not kept. The query is computed again on load: the same configuration is recorded once among the
  trials (keyed by its configuration), so a reload adds no trial. `uiStore` persists only the sidebar's tab and
  whether it is docked open. Each persisted field is checked on load (`sanitizeStrategyState`); a strategy of
  another profile, a replay's cut or an evaluation tab is dropped.
- **Unsaved changes.** `choose` records the strategy as it was chosen (`pristine`: the saved version, the
  example's or the file's; none for new rules and Claude's). A badge says "Unsaved changes" while they differ,
  compared as the editor writes rules (indicators renumbered, `ago` filled in) with every object's keys sorted, so
  an edit undone is not a change; after a reload with such a draft one toast says "Draft restored" with
  **Discard** (back to `pristine`, or to no strategy; it does nothing once another strategy of that name and
  source is not the current one). Edits made while a save is running stay, as unsaved changes.
- **Behind "i" and "?".** `InfoPopover`: a button with `aria-haspopup="dialog"` opening a small non-modal dialog
  that takes the focus; Esc (heard while capturing, so the floating sidebar's own Esc does not also close the
  sidebar) or a click outside closes it and the focus goes back to its button; it opens leftwards.
  The profile's facts and learn link are behind "About the <profile> profile"; the leaderboard's method behind
  "How the leaderboard ranks". The profile's one-line description stays visible.
- **Fewer disclaimers.** One "Claude is off" line under the anchor menu (Describe, Ideas and Claude's families say
  nothing more); "Paper research only, not investment advice" once, at the tab's bottom; the research area's split
  in one sentence with a link to the guide; a link to the guide's backfill instead of a script's command line.
  The research area's count select is named "Number of ideas" (not "Ideas", the section's name).

## Consequences
- An E2E spec or guide walk that needs Evaluate, Leaderboard or Ideas unfolds it from its anchor; one that reloads
  finds the Strategy tab still open (its rail button says Hide).
- The results panel computes the kept run on load, whatever symbol the chart shows; the tab's own "done" line shows
  only for the chart's symbol, as before.
- UX12 (a Strategies view) is out of the plan; the sections are its answer inside the sidebar.
