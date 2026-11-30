# ADR 0063 — Review 3, V6: text colour tokens, worded buttons named by their word, an axe scan in E2E

- Status: Accepted (2026-11-30)

## Context
Review 3's V6 round (`docs/REVIEW3.md`) checked the UX and accessibility of every screen at 1440 and 960 px, with
axe-core, a keyboard walk and the contrast of the text tokens in all six themes and four accents. It found 20 items
(V6-1 to V6-20). The user decided before the round: `@axe-core/playwright` as a dev dependency with a scan of every
screen in E2E, and a confirmation naming the session for a practice session's Delete. After the findings:
- **Contrast (V6-1 to V6-4):** text tokens, not new colours for the chart.
- **Accessible names (V6-11):** a button that shows a word is named by that word; abbreviations keep their worded
  names.
- **Small text (V6-16):** raise it to 12 px.
- **The rest:** every recommendation.

## Decision
- **Colours used as text get text tokens (V6-1 to V6-4).**
  - `--color-accent-text`: the accent mixed with white on the dark themes (50%), with black on Light and Paper (30%,
    50% for the amber accent). `--color-up-text`, `--color-down-text` and a stronger `--color-text-muted` for each
    theme.
  - The chart, fills, borders, candles and the heatmap keep `--color-accent`, `--color-up` and `--color-down`. The
    canvas reads those through `getComputedStyle`, so the tokens it reads stay plain hex.
  - The focus ring is `--color-accent-text`: 3:1 on every surface. The plain accent missed it on the raised surfaces
    of the dark themes, and amber missed it on Light and Paper.
  - The primary button's hover darkens (`--color-accent-hover`). The danger button is `--color-danger`
    (`--color-down` 80% with black): white on `#f23645` was 3.9.
  - `styles/tokens.test.ts` resolves `tokens.css` for every theme × accent and checks 4.5:1 for the text tokens on
    every surface, and on the soft accent of a selected row, 3:1 for the focus ring, and 4.5:1 on the buttons.
    Vitest empties CSS imports, so `tokens.css` alone is included in its CSS processing (`vite.config.ts`).
- **A learn page's coloured symbol is mixed with the text colour.** `\textcolor{#2962FF}{\mathrm{SMA}_t}` ties a
  symbol to its line. A rehype step after KaTeX (`components/katexColours.ts`) rewrites that colour to
  `color-mix(in srgb, <colour> 45%, var(--color-text))`. 45% is the most that keeps all 22 colours at 4.5:1 in every
  theme, and the hue stays. A CSS rule could not do it: Chrome does not resolve `currentColor` inside `color-mix()`
  on the `color` property as the inherited colour.
- **A worded button is named by its word (V6-11, WCAG 2.5.3).** "Indicators", "Structure", "Replay", "Planner" and
  "Alert" are their names. `IconButton`'s new `tooltip` prop keeps the longer text for the eye. Abbreviations ("1h",
  "D", "5D", "min", "log", "ADJ") stay named in words: a screen reader says "1 hour", not "one h".
- **Nothing under the planner in the Tab order (V6-5):** `inert` on the rails, the side panel, the bottom bar and the
  chart while it is open.
- **Destructive deletes confirm, naming the object (V6-6, V6-7):** a practice session (symbol, interval and dates)
  and a saved tax table.
- **The axe scan in E2E (`e2e/a11y.spec.ts`).** It covers the chart, each side tab, the dialogs and each settings
  tab, the learn drawer, the planner's four tabs after a run, a backtest, practice and its results. It runs at
  1440 px, the WCAG 2.1 A and AA rules, and needs zero violations. There are two allowances, each written in the
  file:
  - `label-content-name-mismatch` on a button that shows three characters at most: the abbreviations above.
  - `scrollable-region-focusable` on a list reached from its combobox (`aria-activedescendant`): the arrows move
    through it and scroll it.

## Consequences
- Text in the accent, up or down colour uses the `-text` token. A new theme or accent must pass
  `styles/tokens.test.ts`, and a new screen belongs in `e2e/a11y.spec.ts`.
- The dark themes' accent text is lighter than the accent on the chart (blue `#2962ff` → about `#94b1ff`), and up
  and down text are lighter than the candles. That is the price of 4.5:1 on a selected row.
- No new runtime dependency; `@axe-core/playwright` 4.14.1 is a dev dependency.
