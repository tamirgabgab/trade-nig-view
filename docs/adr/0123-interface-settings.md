# ADR 0123 — Settings › General and the interface of Appearance (DEF3)

- Status: Accepted (2026-12-06); amended by ADR [0248](0248-gains-and-losses-in-two-picked-colours.md) (My colors). Round DEF3 of `docs/DEF_PLAN.md`; the user's answers are in "Answers
  (2026-12-06, before DEF3)". Builds on ADR 0105 (numbers on screen), ADR 0112 (hash routes), ADR 0119 (the
  settings document), ADR 0120 (the `data-gains` root attribute) and ADR 0121 (`SettingChoice`).

## Context
Where the app opens, how long a message stays, what is confirmed, sounds and notifications were fixed in the code,
and the look offered only a theme, an accent and three text sizes. The user asked for them as settings; every
default is today's look and behaviour.

## Decision
- **The document.** A `general` section, first: `start_view` (a view or `last`), `start_tabs` (Sectors, Planner,
  Agents: a tab or `last`), `agents_newest`, `restore_session`, `start_symbol`, `start_interval`, `confirm`
  (`never`, `bulk` default, `always`), `toast_seconds` (3, 5, 8, 10, 15 or null for until closed), `sounds`
  (three switches, off, and `volume`) and `notify` (alerts, accounts, board on; runs off). `appearance` gains
  `density`, `motion`, `pnl`, `focus`, `font`, `number_font`, `chart_text` (null follows Text size, else
  10-16 px), `correlation` and `tone`; `text_scale` takes 0.9 and 1.4 too.
- **Schema version 3.** The watchlist heatmap becomes a strength (`off`, `subtle`, `normal`, `strong`):
  `settings_v2_to_v3` reads a saved `true`/`false` as `normal`/`off`, and the frontend's `upgrade` does the same
  for an imported file; Export writes `schema_version: 3`.
- **The look is CSS.** App sets `data-density`, `data-pnl`, `data-focus`, `data-font`, `data-number-font`,
  `data-tone`, `data-correlation` (purple/teal by itself under blue/orange gains) and `data-reduced` on the root;
  `tokens.css` reads them. New tokens: `--size-control`, `--density-pad`, `--focus-width`, `--focus-offset`,
  `--font-system`, `--font-numbers` (unset by default, so `font-family: var(--font-numbers)` falls back to the
  inherited font, today's look) and the pinned `--color-error`, `--color-error-text` and `--color-success`, so
  errors and the Danger button stay red when the gain/loss pair changes. Every focus ring reads the two focus
  tokens; every `tabular-nums` place reads `--font-numbers`.
- **Motion.** The 18 `@media (prefers-reduced-motion)` blocks became `:root[data-reduced]` rules;
  `useReducedMotion` (React) and `reducedNow` (outside it) decide from the setting and the system, for App,
  `usePresence` and the animated backgrounds.
- **The chart** reads the new tokens when its theme key (theme, accent, pair, font) changes; its text is
  `chart_text` or 12 px × Text size, through `ChartEngine` only. Candle colours set under Chart still win there.
- **General.** `startAtStartPlace` applies the start view and tabs when the address is empty (an address always
  wins) and again when the server's document arrives, until the user moves; `uiStore` keeps the last view and
  tabs in this browser for "Last". `useSessionStart` waits for the stored layout and then, with restore off, opens
  one chart on the start-up symbol and interval, or, with it on, swaps a symbol that is gone for the start-up one
  with a toast. `askFirst` asks before a single removal, a reset or a load under Always through one `PendingAsk`
  dialog (its `ask` in `uiStore` quiets the chart's hotkeys); `RemoveConfirm` removes at once under Never. The
  toast reads its time, never under 5 s with Undo or Show; Until closed shows a ×. `store/notify.ts` plays the
  sounds with Web Audio (no files) and shows a notification only while the tab is hidden and its kind is on.
- **Contrast.** `tokens.test.ts` now resolves hyphenated `data-*` names and bare attributes, and checks both new
  pairs in every theme: the gain/loss text on every surface (4.5:1), text on a 45 % diverging cell and on a Strong
  heatmap tile (60 %), and red-green separation of the pair and of the correlation pair.

## Consequences
- The settings dialog opens on General.
- The shell itself is wider than 375 px (its toolbars), as before this round; the interface E2E checks that the
  Settings dialog fits at 375 px with Comfortable and 140 %.
- A late settings document (a cleared browser) may move the start view after the first paint, once.

## Alternatives considered
- **`@media` plus a class per setting:** two sources of truth; one root attribute keeps the CSS in one form.
- **A weight variable for Bold:** a fallback to `inherit` could lower an existing 600; explicit rules per module.
- **Sound files:** a download and a licence for three beeps; Web Audio tones are enough.
