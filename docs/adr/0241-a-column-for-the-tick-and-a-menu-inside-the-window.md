# ADR 0241 — A column for the tick in menus, and a menu opened at the pointer kept inside the window

- Status: Accepted (2026-12-23)
- Round: ER7 (`docs/DESIGN_PLAN.md`, Phase ER, the phase review `docs/ER_REVIEW.md`); a change to the shared
  `ActionMenu`, no settings field, no `app.db` change, no new dependency.

## Context
`ActionMenu` showed a ticked item's ✓ at the end of its row and nothing on an unticked one. In a menu that mixes
actions and toggles (the camera menu: Copy image, Download PNG, With the background) an unticked toggle looked like
an action, and a ticked one moved its label's end. The phase review asked how a toggle should read; the user chose a
fixed column for the tick on every row, as Windows' menus have it (2026-12-23, ER7 Q2).

The chart's and the watchlist's context menus kept themselves inside the window by a guess of their size (200 × 320
and 240 px wide). The column made a menu 22 px wider than the chart's guess, and a larger Text size already did.

## Decision
- **The tick column.** A menu with at least one checkbox or radio item (`checked` set, or `radio: true`) gives every
  row a 14 px slot before the icon: the tick when on, empty when off or for an action. Every label in such a menu
  starts at the same x. A menu with neither has no slot, so plain menus keep their width. The trailing ✓ is gone.
- **A menu opened at the pointer measures itself.** After each render, a menu placed with `position: fixed` (a
  right-click's menu) reads its own box and moves left or up just enough to end inside the window (never past 0).
  The callers' size guesses are deleted. A menu anchored to a button keeps the position its caller gives it, and the
  ones by the window's right edge open leftwards (`right: 0`), so the column cannot push them out.

## Consequences
- One convention for every toggle in every menu (the camera menu, the chart's right-click, the chart type, the
  page chip, the rail's pins, the watchlist's columns): the reader sees on or off at a glance, and the labels line
  up.
- A context menu stays whole by the window's edge at any Text size, with no number to keep in step with the rows.
- Tested by `ActionMenu.test.tsx` (the column, and a fixed menu moved back inside the window), `smoke.spec.ts` (a
  right-click by the window's right edge) and the walkthrough's step 1903 (the camera menu's labels and its edge).
