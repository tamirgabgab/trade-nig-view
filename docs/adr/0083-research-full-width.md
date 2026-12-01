# ADR 0083 — Research at full width: a rotation player, a diverging correlation matrix, a sector map

- Status: Accepted (2026-12-01)

## Context
G4 (`docs/DESIGN_PLAN.md`) is the Research view's look. The rotation map was a small square beside a table, its
trail drawn whole; the correlation matrix had small cells tinted by one accent colour; and the sectors' members
could be seen only as rows of the returns heatmap. The user's answers (2026-12-01, recorded in
`docs/DESIGN_PLAN.md`): the rotation graph large on the left, the table on its right, a player under the graph, and a
click on a row or a dot follows one symbol; the full correlation matrix in large cells with a diverging scale and its
legend, the picked pair over time beside it; a new Research tab, "Map", at full width; equal tiles coloured by return.
The G7 "Intraday only" tag becomes muted text without a frame.

## Decision
- **Rotation.** Four quadrant tints (`--color-quadrant-*`, 7% of up, warning, down and accent over the background;
  `tokens.test.ts` checks the sector colours at 3:1 and the muted, strong and accent text at 4.5:1 on each).
  - The player is a Play/Pause button and a slider over the union of the trails' days, under the graph. It keeps
    the shown day as an ISO date (null: the last bar, at rest), so a refetch that adds days leaves it on the same
    date. Play starts from the first day (or on from a pause), steps every 700 ms and comes to rest at the last bar;
    it never loops and starts only on a click.
  - Only while it runs do the heads glide (`transform`) and the trail's steps appear (`opacity`); a scrub, a resize
    or a new answer jumps. Under reduced motion the durations are zero (tokens.css). The table and the map's name
    read the shown day; the quadrant follows the backend's rule (100 counts as above).
  - A click on a head, or the follow button in a row, follows one symbol: it and the pointed one stay lit, the
    others fade. A new set or new lengths reset the player and the follow.
- **Correlation.** Cells of 68×44 px coloured on a diverging scale: the up colour for ρ > 0, the down colour for
  ρ < 0, from the background at 0 to a 45% mix at |ρ| = 1 (`diverging(rho, 1, 0)` in `research/format.ts`); a legend
  under the matrix. The picked pair's correlation over time sits beside it (under it below 1100 px).
- **Map.** A new Research tab after Returns. Every member of the universe is one tile, all of one size (the
  universe holds no weights), grouped by sector; the sectors are laid out by a squarified treemap (Bruls, Huizing
  and van Wijk 2000) sized by their member count. `components/treemap.ts` is in-house and tested (areas in
  proportion, in bounds, no overlap, near-square equal tiles); no dependency is added. A tile's colour is its return
  over the chosen period on the returns heatmap's scale (`heat`, a period's full colour at `HEAT_FULL`); a tile
  charts its stock. The data is `/api/sectors/returns`, as served: no backend change. The survivorship warning is
  always shown. A tile too small to see is left out, so no hidden button takes the focus.

## Consequences
- No endpoint, model or number changes: the Research responses before and after the round are identical.
- The treemap is reusable for G5's market overview.
- Below 1100 px the rotation table and the correlation pair go under their graphs; 375 px is out of the profile's
  scope.
