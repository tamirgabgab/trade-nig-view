# ADR 0103 — Shared UI primitives and one trader profile across the app

- Status: Accepted (2026-12-04). Rounds UX2 and UX3 of `docs/UX_PLAN.md`.

## Context
The review of the UI (`docs/UX_PLAN.md`, findings F-5..F-13, V-6, V-7, V-16, V-20, V-23, U-7) found each screen
drawing its own buttons (a dozen `.button`/`.primary`/`.danger` classes), its own segmented strips (radio inputs,
`aria-pressed` buttons, selects), its own badges and KPI tiles, a different "Claude is off" text per panel, and the
trader profiles in three orders, chosen separately on four screens. Number fields read their unit from the label,
reverted a refused value silently, and took `min` as exclusive (callers passed `min={-1e-9}` to allow 0).

## Decision
**Fields (UX2).**
- `NumberField`, `PlannerNumber` and `NumberInput` take an explicit `unit` (₪, $, %, bps) drawn inside the field;
  the chart's money fields use the symbol's currency (`useChartCurrency`). No label parsing.
- One validation pattern, DateField's: a refused value stays as typed, the field is `aria-invalid` with its error
  under it (`aria-describedby`, `role="alert"`) until it is fixed; Escape brings the stored value back. A field
  showing a refused value carries `data-refused`: `useHeldSubmit` holds its form, `heldBy(panel)` holds an action
  outside a form (Start the account, Run backtest, Run), and the field takes the focus. A value changed from outside
  (another profile, a loaded board, the other planner option) drops the refused text.
- `min` is inclusive everywhere; `above` is the exclusive bound (a capital, a risk).
- Labels sit above the field in forms; `inline` only in a one-line toolbar.
- Times and months are `PatternField`s (HH:MM, MM/YYYY, 24-hour) styled as DateField, not native inputs.

**Components (UX3), in `frontend/src/components/`, each with unit tests and axe checks in both themes
(`primitives.test.tsx`):**
- `Button`: `primary | secondary | ghost | danger`, `sm | md`; `danger` is outlined, `filled` only in a confirmation.
  One filled primary per screen.
- `SegmentedControl`: an ARIA radio group, one Tab stop, the arrows move the choice (round the ends), Home/End;
  `manual` makes the arrows move the focus only (Enter or Space chooses) where a choice reloads or drops work.
- `Badge` (`neutral | up | down | warning`, outlined), `Kpi` (`dt`/`dd`, `lead`, `boxed`), `Notice` (a left rule),
  `ClaudeOff` (one Notice per panel with a link to the guide's keys section), `EmptyState` (an icon, a sentence and
  a primary button that does the action).
- **One trader profile**: `store/profileStore.ts` (persisted as `chartlab.profile`) is shared by the Strategy tab,
  the Leaderboard, Recommendations and Reviews; `ProfilePicker` shows `PROFILE_IDS` in one order, Day → Long-term.

## Consequences
- Screens differ only by layout; colour, weight and focus come from the primitives' CSS and the tokens.
- No numeric result moves (indicators, golden models, engine, agents' hashes, journal).
- Accessible names changed where a strip became a radio group (`button` → `radio`); the guide (`docs/guide`,
  `controls.json`) and the E2E specs follow.
- P&L colours, the number formatter and dates stay for UX4.

## Alternatives
- A UI library (Radix, MUI): a heavy dependency for six small components and a different look. Rejected.
- Native `type="time"`/`type="month"`: their text follows the system locale (12-hour on the user's machine).
  Rejected.
- A profile per screen (the previous state): the user chose one shared profile (`docs/UX_PLAN.md`, answers).
