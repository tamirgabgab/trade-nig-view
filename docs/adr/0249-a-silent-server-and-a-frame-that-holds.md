# ADR 0249 — A server that does not answer, and a frame that holds its place

- Status: Accepted (2026-12-24)
- Round: QW2 (`docs/QW_PLAN.md`). Amends ADR [0207](0207-one-process-and-a-smaller-bundle.md) (the page and its server
  are one process). No calculated number moves, no `app.db` migration, no new dependency.

## Context
The page can be open while ChartLab is closed: the window was left open, or the program is still starting. Every request
then fails with the browser's "Failed to fetch", each screen said it in its own way or not at all, and the Portfolio
showed empty tables, which read as "you hold nothing". The same review measured smaller breaks of the frame: the top bar's
last button up to 29 px outside the window, pages that jumped while loading, and eleven orange Missing marks on the Desk
for one missing drawing.

## Decision
**One error, named.** `request()` in `api/client.ts` is the only `fetch` of the API. A `TypeError` there means that no one
answered, and becomes a `ServerDownError` with the sentence the user reads. An error the server did answer with stays an
`ApiError`, and an abort stays an abort.

**Queries wait for the server.** A query that fails with `ServerDownError` is tried again every 3 seconds without end,
and never turns into an error: the data on screen stays, and a screen with none shows its loading state. Any other failure
is tried three more times, the library's default. A query that sets its own `retry` still fails, with the same sentence;
it is asked again when the server is back. Waiting without end has two exceptions, where someone waits for the answer:
- a form: a mutation that failed does not wait for the lists it refreshes (`settled` in `api/settled.ts`), so it says
  why at once;
- a read on a click (`client.query`): it sets `retry: false`.

In development, Vite's proxy answers 500 for a closed backend; it hangs up instead, so both ways of running look the
same to the page.

**One note over every view.** `ServerDown`, mounted once: what happened, from when the screen is, what to do, and Retry.
It is fixed under the top bar and moves nothing. The health check is its only source (every 3 seconds while the server
is silent, 10 otherwise), and it is down from the first failure after the last answer. When the server is back the note
closes, and a layout that could not be saved is saved.
- *Not chosen:* a state in each page (the same words written about twenty times, and gone when the page changes) and
  a page that replaces the view (it would hide the data the user was reading).

**Portfolio tells reading from empty.** Until the accounts and the holdings were read it says "Reading your portfolio…";
a table is drawn only from its own answer, so the transactions stay when only the holdings failed.

**The frame.**
- The top bar has one part that gives way, the layout's button: its name shortens, and below 1,560 px only a save that
  failed is written. Before, no part could shrink, so the last button left the window.
- A chart's width is measured before the first paint, not one paint later, so Markets and Sectors' map keep their height.
  Cumulative layout shift at 1440 × 900: Markets 0.14 to 0.04, Sectors' map 0.33 to 0.01.
- On the Desk, only the step that asks for the drawing (Exits) is Missing. The steps that read it have a state of their
  own, "Waits for the plan", in the muted colour.
- An error of the alert's form is beside its field's name, in a row that is already there, and the field gets the
  keyboard. It is said when the field is left: a line of its own moved the buttons, and the click that left the field
  was lost. The form's date is the app's `DateField`.

## Consequences
- New code calls the API through `request()` or the helpers over it in `api/client.ts`, never `fetch`. A mutation that
  waits for its refresh does it through `settled`.
- `e2e/quick-wins.spec.ts` holds the widths from 1280 to 1920 px, the layout shift under 0.1, and the silent server.
