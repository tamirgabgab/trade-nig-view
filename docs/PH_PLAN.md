# Phase PH — ChartLab on the phone (plan)

- Status: **done, PH1 to PH4, and approved by the user** (2027-01-01, [ADR 0320](adr/0320-a-door-for-the-phone.md), [ADR 0321](adr/0321-the-phones-app.md), [ADR 0322](adr/0322-the-phones-chart-and-markets.md), [ADR 0323](adr/0323-the-phones-last-look.md)); its security review is [PH_REVIEW.md](PH_REVIEW.md), and its steps on a real phone stay open in `HANDOFF.md`, for when the user chooses.
- Asked for by the user on 2027-01-01: an app to open on the phone, comfortable to look at things with.
- **The user's answers so far (2027-01-01):** an Android phone; from outside the home too; the computer is on only sometimes when they want to look.
- **What it is:** the same ChartLab, running on the user's computer, opened by the phone as an installed app: an icon, a window of its own, no address bar. No app store, no server in a cloud, no copy of `app.db`
  anywhere else.
- **To look, not to change.** The phone reads. Nothing on it adds a transaction, changes a setting, deletes, or starts a run.
- **Safety, unchanged** (CLAUDE.md §10): paper only, no broker. ADR 0056 says "this machine only"; PH1 amends it by one narrow door, described below.

Contents: [what was measured](#what-was-measured) · [how it connects](#how-the-phone-reaches-the-computer) · [the door](#the-door-what-the-phone-may-do) ·
[computer off](#when-the-computer-is-off) · [the screens](#the-screens) · [rounds](#rounds) · [tests](#how-it-is-tested) · [risks](#risks) · [questions](#questions-before-the-rounds) · [left out](#left-out)

## What was measured
Eight pages on the E2E data with a sample ledger, on a screen of 390 × 844 with touch (2026-12-31 by the app's clock):

| What | Found |
|---|---|
| Today, Portfolio, Markets, Status, Calendar | Readable already: the cards stand one under the other |
| Chart | Works; the drawing tools and the side rail take about a quarter of the width |
| Planner | Crowded: in the deposits table a date's button covers the start of the amount |
| The page's width | 557 to 837 px on a screen of 390: the top bar does not fit, and widens every page |
| Buttons, links and fields under 40 px high | nearly all: 77 of 78 on Today, 102 of 102 on Portfolio |
| To install it | Missing: a manifest, and icons of 192 and 512 px |

So the pages exist and most of them fold by themselves. What is missing is a frame for a phone, a size for a finger, and above all a safe way in.

## How the phone reaches the computer
ChartLab answers on `127.0.0.1` alone, and **it has no password**, because nobody else could reach it. That must stay true for everything but one door.

| Way | Verdict | Why |
|---|---|---|
| **A private network of the user's own devices** ([Tailscale](https://tailscale.com/docs/features/tailscale-serve)) | **Recommended** | Encrypted from device to device, works away from home, opens no port to the internet, and gives the HTTPS that Chrome needs to install an app |
| The home's Wi-Fi alone | No | Does not answer the user's need, and HTTPS would need a certificate installed on the phone by hand |
| A port opened on the router, or a public tunnel | **Never** | The portfolio would be on the internet behind one check |
| A server in a cloud | No | Always on, and the ledger would leave the computer |

What the user should know before choosing it:
- It is a service of another company, with an account of the user's own. They make the account and install it on both devices; ChartLab does neither, and keeps no key of it.
- Turning its HTTPS on **publishes the computer's name** in a public list of certificates ([its own guide says so](https://tailscale.com/docs/how-to/set-up-https-certificates)); the name, not the access. So the name should say nothing personal.
- `tailscale serve` shares with the user's own devices. `tailscale funnel` shares with the whole internet: the setup script never runs it, and refuses to go on while it is on.

## The door: what the phone may do
**The private network is not trusted as a password.** A second device on it, or a mistake in its settings, must still find a closed door. So there are two locks, and a list.

1. **A port of its own.** The phone never reaches ports 8000 and 5173. A third listener, on `127.0.0.1` too and off until the phone is set up, is the only one `tailscale serve` is pointed at. The network's host name is allowed there and nowhere else, so ADR
   0056's checks stay as they are for the computer.
2. **Pairing, once.** Settings › Phone shows a code for five minutes. The phone types it and gets a random key of 256 bits, in a cookie that scripts cannot read (`HttpOnly`, `Secure`, `SameSite=Strict`). The computer keeps only its hash. After five wrong codes the code is dead. Settings lists the paired phones, when each was last
   seen, and **Disconnect**, which works at once.
3. **A list of what may be read; the rest is refused.** The API has 191 `GET`s and 260 endpoints of other methods (2026-12-31). The door passes only the ones a phone's page uses, by name. A new endpoint is closed until it is added. The few `POST`s that only compute (the net worth) are on the list one by one; everything that writes is a 403, whatever
   the page sends.

Never on the list: keys and their state, the chat and everything that costs money, the settings' writes, backups, imports, files, the agents' controls, `/api/docs`.

**If the phone is lost:** Disconnect on the computer, and remove the device from the private network. The phone's own lock is the first lock; an app lock with a fingerprint is a question below.

## When the computer is off
The user's computer is on only sometimes, so this is part of the phase and not an extra.
- **The last look is kept on the phone:** the answers of the pages last opened, so the app opens without the computer. A bar at the top says **Computer off. As of 31/12/2026 18:40**, and every number under it is of that time. It is never shown without its time.
- **So amounts are kept on the phone.** That is the price, and it is the user's choice, page by page or not at all. They are deleted by Disconnect, by a switch in the app, and after seven days with no connection. Disconnect reaches a phone that is off only when it connects again; the seven days are for that.
- **ChartLab does not have to be open.** The hidden backend that exists (`scripts/install-agents.ps1`, **Background always**) serves the phone too, so the computer needs to be on and awake, not in use.
- Waking the computer from away is left out: it needs a device at home that is always on.

## The screens
One frontend, not two: the same components and the same numbers, in a frame of their own (`src/phone/`, loaded only there).

| Screen | On the phone |
|---|---|
| **The frame** | A bar at the bottom: Today, Portfolio, Chart, Markets, More. No top bar. Targets of 48 px. Back works as on Android |
| **Today** | The home page: the portfolio's card with its chart, what is ahead, the goals |
| **Portfolio** | The headline, then Holdings as two lines a holding instead of a wide table, Performance, Net worth, Income |
| **Chart** | The bars, a symbol's search and the watchlist, the interval, six indicators; a finger for the crosshair, two to zoom. Drawings are shown and not edited |
| **Alerts** | What rang, newest first; the state of each |
| **More** | Alerts, Calendar, Status, the app's lock. Hide amounts is the eye in the top row |
| Not on the phone | Planner, Research, Strategy, Agents, Settings, Learn: they are for a desk. Each can join later if it is missed |

**Hide amounts** is the phone's own, apart from the computer's: on a bus it is wanted more often.

## Rounds

| Round | What | Size | Needs |
|---|---|---|---|
| PH1 | **The door.** The listener, the pairing, the list, Settings › Phone, a setup script for the private network that checks itself, an ADR that amends 0056. At its end the phone opens today's pages, as they are | M | — |
| PH2 | **The frame, Today and Portfolio**, and the installation: the manifest, the icons, the window of its own | L | PH1 |
| PH3 | **Chart, Alerts, Calendar and Markets** for a finger | M | PH2 |
| PH4 | **The last look** when the computer is off, the app's lock, and the close: a security review, the guide, one demo | M | PH3 |

PH1 comes first because nothing else is worth having without it, and because it can be tried on a real phone at once: if the way of connecting is not comfortable, the phase stops there and little was spent.

**Each round leaves:** an ADR; numbered demo steps in `e2e/demo-ph.spec.ts` with its video, on a phone's screen; at most five steps for the eye on the real phone; the guide (a chapter **On the phone**) and `controls.json`.

## How it is tested
- **Every route of the app, one by one,** through the door: refused unless it is on the list. The test reads the routes from the app, so a new one is covered by itself.
- **Nothing is written:** every listed route is asked with a paired phone, and `app.db` is byte for byte what it was.
- **The locks:** no cookie, a wrong one, one of a disconnected phone, an old code, six codes, another Host, another Origin, a code used twice: each refused, with the same answer and no hint.
- **The computer's ports** refuse the private network's host name, and behave as before for everything else.
- **No secret** in any answer of the door, in the phone's stored answers or in the log.
- **The screens:** at 360, 390 and 412 px wide nothing is wider than the screen and no target is under 48 px; a number on the phone is the number on the computer, from the same endpoint.
- **Without a computer:** the kept answers with their time; a kept answer older than seven days is gone; after Disconnect nothing is left.
- **No network in the tests:** the private network is never used; the door is tested on `127.0.0.1` with its host name.

## Risks
- **Security is the risk of this phase.** It opens what was closed. Hence two locks, a list that is closed by default, no writing, and a review of its own in PH4. The door is off until the user sets it up, so whoever does not use it has the ChartLab of today.
- **A service of another company** may change or close. Only the setup script knows it; the door works behind any private network with HTTPS.
- **The numbers that exist: none should move.** No calculation is touched.
- **The computer's frontend** must not grow: the phone's frame is loaded only on the phone, and the size of the first load is compared before and after.
- **The battery and the data:** pages ask when they are opened and when they are pulled down, and live prices run only while a chart is on screen.

## Questions before the rounds

| Round | Question | Recommendation |
|---|---|---|
| PH1 | A private network through Tailscale, with an account of your own? | Yes |
| PH1 | How long does a pairing last? | Until Disconnect, or 90 days without use |
| PH1 | **Answered 2027-01-01** | Yes to both; the pages of the table above and no more; the setup script offers the hidden backend; a pairing and a dead code are said in the notification centre alone; the address as a QR code |
| PH2 | Does the app open with the amounts hidden? | Yes, a tap shows them |
| PH2 | Which five are in the bottom bar? | Today, Portfolio, Chart, Alerts, More |
| PH2 | **Answered 2027-01-01** | Hidden at every opening; Markets in the bar, Alerts in More; four tabs made for the phone and the other five from a list; a holding's second line by a switch, the last session or since it was bought |
| PH3 | A chart by the computer's layout, or one of its own? | Its own: the computer's indicators do not fit a narrow screen |
| PH3 | **Answered 2027-01-01** | Its own, with six indicators by a tap; the whole screen when held sideways; in Markets the movers, the sectors as a list, the news, then breadth and macro |
| PH4 | Keep amounts on the phone for when the computer is off? | Yes, for seven days, with a switch |
| PH4 | A fingerprint before the app opens? | Android's own lock first; one of ChartLab's only if it is missed |
| PH4 | **Answered 2027-01-01** | Everything, amounts too, for seven days; the charts of what is held and every chart opened; no lock of ChartLab's now; and first of all more of the past than of the future: the transactions, the calendar's past, Today's order, a day to go to on the chart |

## Numbers kept for this phase
ADR 0320 to 0329 and demo steps 2500 to 2549; `app.db` stays at version 21 (the paired phones are in a small file in `data/`, not in the database, and a restore asks to pair again).

## Left out
- **An app from a store,** in Kotlin or otherwise: much more work, and nothing for looking.
- **Typing a transaction on the phone.** It is the first thing that may be missed; it would need its own review, since the door would no longer be read only.
- **Notifications of the app's own:** Telegram already brings the alerts to the phone.
- **An iPhone:** nothing here forbids it, and it is not tested.
