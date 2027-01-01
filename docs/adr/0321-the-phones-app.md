# ADR 0321 — The phone's app: a frame of its own around the same pages

- Status: Accepted (2027-01-01)
- Round: PH2 of Phase PH ([PH_PLAN.md](../PH_PLAN.md)), on ADR 0320 (the door), 0254 (Hide amounts) and 0112 (the address and Back). `app.db` stays at
  version 21. No new library.

## Context
PH1 opened ChartLab's pages on a phone as they are on a desk: readable, 557 to 837 px wide on a screen of 390, and nearly every button under 40 px.

The user's decisions (2027-01-01): amounts hidden at every opening until a tap; Today, Portfolio, Chart, Markets and More in the bottom bar;
four tabs of the portfolio made for a phone and the other five from a list; a holding's second line by a switch between the last session and
the gain since it was bought.

## Decisions
### 1. One frontend, two frames
- `src/phone/` replaces the top bar and the drawing tools with a row above every view and a bar under it. The pages inside are the same
  components on the same endpoints, so a number on the phone is the computer's by construction. Only the holdings are laid out anew, two lines
  each, from the same cells of the same rows (`holdingRows`); the portfolio's tabs moved to a file both pages use.
- The frame and the portfolio are chunks that the computer never asks for. What starts the phone and its sizes are about 2 kB of the code that both
  load: as a chunk of its own, a connection lost at that moment left an empty page with nothing to press.

### 2. Sizes by one stylesheet
- `phone.css` works under `:root[data-phone]`: every button is at least 48 px high, except a word inside a sentence, the chart's own controls
  (PH3) and a map's tiles, whose heights say something. A table wider than the screen scrolls by itself, its rows' names staying, and its header does
  not cover its first line; one that always fits (the calendar's month) is left as it is. A dialog never widens the page.
- **One pixel past the screen shrinks the whole app**: Android widens the layout to what overflows, and every view after it stays small. So the
  chart's row of ranges scrolls, and the walkthrough measures every view.

### 3. To look, not to change
- What adds, edits, confirms or deletes is marked `data-edits` in the code and is not shown there; a choice that says something (a security's
  country, a fund's fee) is shown disabled. This is comfort: the door refuses it whatever the page shows.

### 4. Hidden at every opening
- The amounts are hidden before the first render, and again each time the app is left. Coming back to it is an opening too, and Android's list
  of open apps shows the last picture of each.
- On the phone the switch is the phone's alone: the computer's value is neither taken nor written.

### 5. Installed from the page
- The manifest and its icons are linked on the phone only, and the door gives these four files without a key: Android may ask for them without the
  page's cookie, and they say no more than the page that asks for the code. The app opens on `/#/today`.
- There is no service worker: nothing is kept on the phone. What is kept for a computer that is off is PH4's question.

### 6. Fewer bytes and less battery
- Answers at the door are compressed, a third of the bytes over a phone's network; the computer's two ports are as they were, and a stream is
  never held back.
- Live prices run only while the chart is on the screen, and are forgotten when it is left, so no view calls an old price live. The notifications are
  not polled while the app is hidden.

## Checked
- On the E2E data, in a browser that is told it is a phone: installable by Chrome's own check; amounts hidden at the opening and after a reload;
  the bar, More and Back; the holdings' values against the computer's table; no button that edits on any of the nine tabs.
- At 360, 390 and 412 px: Today and the four tabs have nothing wider than the screen and no target under 48 px, and pass the accessibility
  rules; at 360 px the other views are not wider than the screen.
- The first load of the computer's page: 1,677 kB after and 1,672 kB before (541 and 538 compressed), for the sizes, the marks and the checks of
  where it runs. The phone's frame and portfolio are not in it.
- **Not checked here:** a real installation on Android, and the app in a hand. Those are the demo's steps.

## Left for later
The chart, Alerts, Calendar and Markets for a finger (PH3). Until then they fit the screen and keep the computer's small buttons.
