# ADR 0107 — One meaning per word, flows that finish, long runs in the top bar, and the Planner's cards

- Status: Accepted (2026-12-05). Rounds UX6 and UX7 of `docs/UX_PLAN.md` (U-5, U-6, U-8, U-11, U-12, U-13, V-15).
  The words and the flows are the user's decisions of 2026-12-05 (`docs/UX_PLAN.md`, "Answers (before UX6 and UX7)").

## Context
The review found one word for several things (Portfolio ×3, Scenario ×2, board, ticket and Recommendations for one
screen, Evaluation for a record), a saved model that led nowhere, Start an account that failed after the click,
empty screens with no next step, a leaderboard row's detail far below the table, long runs that stopped when their
page was left and said nothing when they ended, side panels without Esc, and a sector link from Markets that opened
Sectors anywhere. The Planner looked like a developer form (notched legends, a dashed nested fieldset), its Compare
and Apartment errors did not lead to the input, Reset inputs and Load scenario could not be undone, Compare could not
show what A and B hold nor take a saved option as B, and its notes ran to 600 characters.

## Decision
**Words (UX6).** The strategy picker groups **Models** (saved from a leaderboard: the catalog's `model` flag) and
**My strategies**; Agents says **Recommendations** (no board, no ticket on screen); an account's and an agent's
record tab is **Track record**; Recommendations' capital card is **Capital split**; a watchlist backtest's portfolio
is **All symbols together**; the Planner's rate and inflation scenario is a **Rate path** (a saved scenario stays a
scenario); Accounts' Portfolio stays. Guide headings and anchors follow.

**Flows (UX6).**
- After Save, a leaderboard row offers **See its recommendations**, **Start an account** (disabled with its reason
  when the model has no edge or the profile has a live account) and **Open in the tab**. One row's detail opens in a
  row under it, the top one at first.
- The UI store carries intents (`agentsGo`, `pageGo`, `settingsTab`, `sectorFocus`): a page takes one in render
  (a `seq` it has not taken), and a tab that consumes it clears it. Every intent takes its `seq` from one counter
  (`goSeq`), so one cleared after use is never mistaken for one already taken.
- Agents opens on the profile of the newest model when the current profile has none. An empty state's action does
  the thing; a blocked action is disabled with its reason as a line (`aria-describedby`) and a tooltip.
- Side panels close on Esc and give the focus back (`useEscape`, which leaves an Escape a field already handled).
- A sector link opens Sectors › Returns with the row open, scrolled to and focused.

**Long runs (UX6).** `jobStore` holds the runs going on: a leaderboard, the Planner's Compare and Withdraw
simulations, a backfill. The top bar shows each as a chip (name, percent, time left as its tooltip) that goes to its
screen; when one ends while its screen is not the one shown, a toast says so with **Show**. A Planner job is no
longer aborted when its page is hidden (`<Activity>` runs effect cleanups): a loaded scenario aborts it on the next
progress tick instead. The shell's leaderboard and backfill observers share their query keys and poll only while a
run is on.

**The Planner (UX7).**
- `Card` (a `role="group"` named by its `h2`) replaces every fieldset; a mortgage track is a group with an `h3` and
  its remove button, a rule above it.
- An apartment's and a comparison's errors name their input (`home_start`, `home_end`, `home_equity`,
  `home_tracks`, `contents`; an option's as `b.home_equity`); `PROBLEM_FIELDS` maps each to its id, name and tab, and
  **Go to the field** opens the tab and the option, then scrolls to the input and focuses it. A comparison names only
  these (its dates are derived, so a market account's `sell` is not one), and no fix date.
- Reset inputs and Load scenario show a toast with **Undo** (`plannerSnapshot`); undoing a load starts the tabs'
  results again.
- Compare shows a line per option and, when option B has its own forms, "N inputs differ" with a table of them
  (the inflation left out: a comparison runs on option A's). **Load as option B** takes one option of a saved scenario
  (A by default) as option B, its forms and what it holds, and keeps option A.
- Notes are one or two sentences; what they said is in the guide and the learn pages.

## Consequences
- The toast has a generic action (`{label, run}`): Undo and Show are both actions.
- `StrategySummary.model` is new in the API (`schema.ts` regenerated).
- A test that mounts a page twice resets the UI store's intents.
