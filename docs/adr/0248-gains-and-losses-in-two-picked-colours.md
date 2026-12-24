# ADR 0248 — Gains and losses in two colours the user picks

- Status: Accepted (2026-12-24)
- Round: QW1 (`docs/QW_PLAN.md`; the user's answers are in it). Amends ADR
  [0123](0123-interface-settings.md) (the gain and loss pairs). No calculated number moves, no `app.db`
  migration, no new dependency.

## Context
Settings offered three pairs for gains and losses. The user asked for any two colours, with green and red staying the
default, and for every gain and loss to be coloured: Today, the Screener and the Portfolio wrote them as plain text. Two
things can go wrong. A picked colour may be unreadable on one of the eight themes (navy on Dark, yellow on Paper). And
one pair of tokens, `--color-up` and `--color-down`, coloured both what is written and what a chart draws, while the user
wants the candles and the volume to stay as they are.

## Decision
**A fourth choice, My colors.** `appearance.pnl` gains `my_colors`, and two fields are added, `gain_color` and
`loss_color`: a `#rrggbb`, or null for the theme's own green or red. Both have a default, so a document saved before the
round reads as it did. Another pair may be chosen meanwhile; the picked colours are kept.

**What is written and what is drawn are separate tokens.** `--color-up` and `--color-down` are the chart's: the
candles, the volume, the lines and areas a chart draws, and My colors never touches them. Numbers, badges and flashes
use `--color-up-text`, `--color-down-text` and the `-flash` pair, as before. The colour behind a number (the heatmap,
Sectors' cells, Monthly returns, the lessons) moves to its own pair, `--color-gain-fill` and `--color-loss-fill`, which
the three pairs set to the same values as before. My colors writes these six on the root element, over the theme's. The
three built-in pairs go on changing candles and numbers together.

**A picked colour is made readable, never refused.** As text it moves toward white or black, whichever is the farther
from the theme's background, in 50 steps, and stops at the first that passes 4.5:1 (7:1 on High contrast) on every
surface a number is written on, a selected and a hovered row included. As a fill it moves toward the background until the
number on it passes. It is computed when a colour or the theme changes, and rounded to whole channels before the check, so
what is written is what was checked. The built app's CSS writes a token shorter than `tokens.css` does (`#fff`,
`#2962ff2e`), so both forms are read; if a token cannot be read, the colour is shown as it was picked.

**What is said, not blocked.** Two colours closer than 0.15 in OKLab get a line saying that they are hard to tell apart.
A colour as close to the correlation's pair gets a line too. Correlation does not switch by itself as it does with Blue
up, orange down, since no fixed rule would hold for any colour.

**What is a gain or a loss.** A change, a return, a profit or an R that already happened, in percent or in money, through
one component, `Gain`, and the rule that exists (`data-dir`). Zero has no colour. Not coloured:
- a weight, a volatility, a probability, a tax, a fee;
- **an estimate with its interval or its significance beside it** (Sectors' events, Seasonality, the study card, a
  machine's follow-ups): a green mean whose interval holds zero would read as evidence.

## Consequences
- Errors, Danger, warnings and the connection's dot keep their colours, whatever is picked. Settings › Numbers' Color
  gains and losses still turns everything off.
- Terminal mode's candles stay amber (ADR 0239); its numbers take My colors.
- A new tinted cell uses `--color-gain-fill` and `--color-loss-fill`, a new drawn mark `--color-up` and `--color-down`.
  `tokens.test.ts` checks the fills on every theme and pair.
- The same picked colour may look slightly different on two themes.
- No tint under plain text is stronger than 55%. The parameter sweep's grid went up to 70%, and now stops there too.
- `e2e/quick-wins.spec.ts` measures the contrast on all eight themes of the built app, since a unit test that reads
  `tokens.css` as text does not see what the build made of it.
