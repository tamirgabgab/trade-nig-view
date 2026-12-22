# ADR 0227 — The theme's own accent, Follow Windows, High contrast and True black

- Status: Accepted (2026-12-22)
- Round: ER3 (`docs/DESIGN_PLAN.md`, Phase ER; ER-F5, A4, A5, Q5); extends ADR 0015's theme presets and Settings ›
  Appearance's accent. The settings document's schema goes to version 4 (a saved blue accent moves) and
  `appearance` takes three fields. No new dependency.

## Context
An accent was the same blue on every theme unless picked by hand, so Amber terminal and Paper showed a blue that is not
theirs (ER-F5). The theme was one pick: a user who works by day and at night switched it by hand. And there was no
preset for low vision (text at 7:1) or for an OLED screen (black off).

## Decision
- **An accent "Theme's own", the default (Q5).** Amber on Amber terminal, terracotta `#b5532a` on Paper (the user's
  pick, with white text on it at 4.5:1), blue on the others. `tokens.css` gives it as `[data-accent='theme']`, with the
  two presets' own rules after the blue, so a swatch shows its preset's own accent too. A pick by hand still wins.
  **Schema version 4:** a saved `blue` accent becomes `theme` (`settings_v3_to_v4`, the same step in the frontend's
  import of an older file), since blue was the default and nobody could tell a chosen blue from the default one; a
  file of version 4 keeps its blue. Blue stays a choice.
- **Follow Windows** (the user's layout A): a checkbox under the theme swatches with two selects, By day (Light,
  Paper) and At night (the six dark presets), off at first. On, the theme on screen is the night preset when
  `prefers-color-scheme` is dark and the day preset otherwise, live as Windows switches. A swatch or the sun/moon
  button picks by hand and turns following off; the sun/moon button then shows the other family's pick. A switch of
  Windows is not a change of the settings: nothing is saved. Three fields in `appearance` (`follow_system`,
  `day_theme`, `night_theme`, with `DayTheme` and `NightTheme` so a preset of the wrong family is refused), with
  defaults, so no migration for them.
- **One source of the system's scheme.** `useShownTheme()` reads the picks and one `matchMedia` listener in a small
  store, so every component showing the theme re-renders in the same commit as the root's `data-theme`. With a list
  per component the chart repainted a commit early, with the old tokens (found by the E2E test of a system switch).
- **High contrast** (the user's dark grey, B): background `#121212`, white text, borders `#5e5e5e` and `#8c8c8c`; the
  text, the muted text, the accent text and the gain and loss text keep 7:1 on every panel, for every accent and
  every gain/loss palette (`tokens.test.ts`). Dark only.
- **True black** (all black, A): background and panels `#000`, the lines dim, the dark base's text. Dark only.

## Consequences
- Eight presets; the swatch grid is four rows of two. The look matrix (`e2e/look-matrix.spec.ts`) covers both new
  ones with every chart background.
- A user who saved blue before ER3 sees amber on Amber terminal and terracotta on Paper, and blue elsewhere as before.
- Follow Windows needs the system's scheme, which Playwright emulates (`e2e/themes.spec.ts`); on the user's Windows it
  is a demo step for the eye.
