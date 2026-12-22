# ADR 0220 — One selected state, the UX profile brought up to date, and the look matrix

- Status: Accepted (2026-12-22)
- Round: ER0 (`docs/DESIGN_PLAN.md`, Phase ER); refines ADR 0103 (the shared `SegmentedControl`). No setting, token,
  control or number changes. No new dependency.

## Context
The review of Phase ER found the selected state drawn two ways (ER-F8): the segmented control added a 1 px accent frame
on its soft fill, while the view switch, the intervals, the icon buttons and Settings' sections were filled only. A
frame on a selected segment also read like the focus ring. `.ux-profile.md`, which every UI skill reads first, lagged
`tokens.css` (ER-F7): "nothing below 12 px" while the caption is 11 px, `--font-size-xl` (now `--text-title`), fields
filled with `--color-surface-raised` (now `--color-field`), Text size "110 or 125 %" (now 90 to 140 %) and a fixed font
(a setting since ADR 0123). The later rounds of Phase ER change themes and backgrounds and need a before and an after.

## Decision
- **One selected state**, by the user's choice of two mock-ups (Q7, option A): a control with no border at rest (a
  segment, the view switch, an interval, an icon button, a section in a list) is `--color-accent-soft` with
  `--color-accent-text`, and no frame; the transparent border keeps its size. A thing with a border at rest (a card,
  a swatch, a heatmap tile, a list item, a day toggle) turns that border to the accent. A cell whose fill is a value
  (a heat or correlation matrix, a calendar day) takes a 2 px inset outline. Only `SegmentedControl` changed.
- **The profile** states the seven type roles with their sizes and uses, Text size's five steps, the font and
  numbers font settings, `--color-field`, `--size-control` (Density), the focus ring's two widths, the Motion setting
  and the root attributes of ADR 0123; the backgrounds' rule (behind the chart only, about 12 % or less) is restated
  unchanged, as Q1 and Q2 are not yet answered.
- **The look matrix**: `e2e/look-matrix.spec.ts`, skipped unless `LOOK_MATRIX=<label>`, run by
  `scripts/look-matrix.ps1` / `.sh [label]`, shoots every theme with every chart background (Motion: Reduced, so an
  animated one is its still frame; Image with a generated picture) and every view in Dark and Light at 1440 × 900 on
  the E2E data into `data/look-matrix/<label>/` (not in git), 68 pictures in about two minutes. Each cell sets the
  whole look before its shot and checks `data-theme` and `data-backdrop`. Its lists of themes and backgrounds fail
  the typecheck when the settings model gains one.

## Consequences
- The guide's screenshots that show a selected segment lose a 1 px frame; they are retaken in ER7 with the rest.
- The demo walkthrough `e2e/demo-er.spec.ts` checks the segment's fill against the current view's, with no frame.
- CI does not run the look matrix: pixels differ between machines, and it is a tool for the eye.

## Alternatives considered
- **A frame on every selected control (option B):** bolder, but it reads as the focus ring and touches more files.
- **A pixel comparison in CI:** fonts differ between Linux and Windows; the matrix is for a person's before and after.
