# ADR 0120 — Settings › Numbers: how every number is written, in both formatters (DEF1)

- Status: Accepted (2026-12-06). Round DEF1 of `docs/DEF_PLAN.md`; the user's answers are in "Answers
  (2026-12-06, before DEF1)". Builds on ADR 0105 (one formatter, the 2-digit rule) and ADR 0119 (the settings
  document).

## Context
UX4 (ADR 0105) made `format(value, kind)` the one way a number reaches the screen, with one table of digits
(`DIGITS`) and a fixed look (half away from zero, a comma, a true minus, "+" on gains), and gave the backend a
twin, `app.display.fmt`, for the text it writes. DEF1 turns that look into settings without a second formatter,
and keeps the user's rule: at most 2 decimals on the screen, display only, with the exceptions (a price by its
tick, a crypto quantity, statistics and the ₪/$ rate). The two formatters also differed: the backend's
`quantity` was always 4 significant digits (the frontend's only for crypto) and it had no `volume`.

## Decision
- **One section of the settings document, `numbers`** (`app/models/settings.py`, `Numbers`), each default
  today's look, so nothing moved on the first day:
  - `digits`: percent (and fraction), money, ratio, number, bps, quantity 0–2; stat and fx 0–4 (3);
  - `price`: `tick` or `fixed` with `price_digits` 0–8;
  - `rounding`: `halfExpand` (default), `halfEven`, `ceil`, `floor`, `trunc`, by `Intl`'s names; Python's
    `decimal` has each (`ROUND_HALF_UP`, which is half away from zero, `ROUND_HALF_EVEN`, `ROUND_CEILING`,
    `ROUND_FLOOR`, `ROUND_DOWN`), both rounding the shortest decimal of the double;
  - `grouping`: a comma, a narrow no-break space (U+202F), or none;
  - `negative`: a minus, brackets, or red only;
  - `plus`: "+" on the values that are signed;
  - `compact`: off, or 10K/100K/1M/1B for money, number, quantity and count (volume is always compact; prices,
    percents and statistics never); up to 2 decimals, as `Intl`'s compact notation (the unit chosen again when
    rounding reaches 1000 of it; grouped from 5 integer digits);
  - `zero`: with the kind's digits, or bare ("0") for an exact zero only (one that rounds to zero keeps its
    digits; "—" stays "missing");
  - `color_gains`: a gain or loss in the up/down text colour, or the text colour.
- **The frontend.** `formatNumber.ts` keeps `format`; it reads a module value set by `settingsStore` (at start and
  on each change). `App` reads the section, so a change re-renders the app at once; `ChartArea` (memoised) reads
  it too and takes a price's digits from `priceDigits(tick)`, so the axis, crosshair and legend follow a fixed
  price. Gains and losses take two new tokens, `--color-gain-text` and `--color-loss-text`, which become the
  text colour under `:root[data-gains='off']` (the error and badge uses of `--color-down-text` keep it).
  "Red only" writes the minus; `inColor(text)` drops it where the value is coloured (a Kpi with `tone`, a
  `data-dir` cell, the watchlist's and legend's change, Markets, the trades' P&L), only while the colours are on.
- **The backend.** `fmt` reads the section from `app.display` (one value, set at start from the document and on
  every `PUT` or `DELETE /api/settings`), so new text reads as the screen; text already stored stays as written.
  It has no colour, so "red only" writes the minus. `quantity` is 2 decimals and `crypto=True` gives 4
  significant digits (the agent's journal passes it, so its text did not move); `volume` is new.
- **One scoreboard.** `frontend/src/components/formatVectors.json` (77 vectors over every setting) is passed by
  `formatNumber.test.ts` and by `tests/unit/test_display.py`. Each side also has a property test over the five
  modes: the frontend against its scalar model (BigInt, 10,000 draws, half the halves exact), the backend with
  hypothesis (within one step, on the mode's side, equal to `Decimal.quantize`).
- **The dialog.** A **Numbers** section (Reset section, a line each in the search index) with the preview table
  at its top: a row per kind, the columns 2.345, −2.345, 1,234,567.891 and 0, written as the settings say and
  marked `data-digits` (its samples are typed). `e2e/digits.spec.ts` checks the rule at other settings and that
  a change shows at once and survives a cleared browser.

## Consequences
- A number's look is one place to change; the 2-digit rule is enforced by the settings' ranges, not only by
  convention. CLAUDE.md §5 and ADR 0105 hold unchanged.
- The chart's price axis follows the digits (tick or fixed) but writes its labels with Lightweight Charts' own
  formatter: no thousands separator and its own rounding, as before.
- Each later round that writes a number uses `format`; a new coloured gain or loss calls `inColor` and uses the
  gain/loss tokens.

## Alternatives considered
- **A hook (`useNumbers`) in every component that formats:** some 300 call sites, for what a re-render from the
  root gives (no `useMemo` held a formatted string; the memoised chart reads the section itself).
- **The backend reading the document on every `fmt`:** a database read per number; the value is replaced on save.
- **"Red only" everywhere:** text with no colour (sentences, tooltips, the backend's notes) would lose its sign.
- **"—" for zero:** it already means a missing value.
- **Digits for crypto quantities and volume:** kept fixed (the user's answer); rounding and the separator still
  apply.
