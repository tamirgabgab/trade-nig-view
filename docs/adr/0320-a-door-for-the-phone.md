# ADR 0320 — A door for the phone: a port of its own, paired once, read only

- Status: Accepted (2027-01-01)
- Round: PH1 of Phase PH ([PH_PLAN.md](../PH_PLAN.md)). **Amends ADR 0056** ("this machine only") by one port; on ADR 0207 (the one
  process), 0189 (the notification centre) and 0291 (the page's policy). `app.db` stays at version 21. One new library of the page: `uqr`.

## Context
The user wants to open ChartLab on an Android phone, away from home too, to look at things. ChartLab answers on 127.0.0.1 alone and has no
password, because nobody else could reach it. Whoever reaches it can read the portfolio, delete it and change every setting.

The user's decisions (2027-01-01): a private network through Tailscale with an account of their own; a pairing lasts until Disconnect or
90 days without use; the pages of the plan's list; the setup script offers the hidden backend; a pairing and a dead code are said in the
notification centre alone, not on Telegram; the address is scanned as a QR code.

## Decisions
### 1. A port of its own, told by the socket
- `app.serve` opens 127.0.0.1:8473 only when `data/phone/address.txt` names this computer on the private network, and tells the app its number
  (`CHARTLAB_PHONE_PORT`). Without the setup there is no such port.
- A request is the phone's **by the socket it came on** (`scope["server"]`), which no header changes. Everything else goes through ADR 0056's
  checks, unchanged: on 8000 and 5173 the network's name is a 400, so a sharing pointed at them by mistake opens nothing.
- At the door, in order: the one host name; no request the network marks as coming from the internet (`Tailscale-Funnel-Request`, which
  Tailscale sets itself and strips from what clients send); our own origin for anything but a `GET`; a paired phone; the list.

### 2. Paired once
- Settings › Phone shows a code of eight digits for five minutes; the fifth wrong try ends it. So a guess succeeds once in 20 million codes,
  and only while one is on the screen. Every refusal is the same answer, whether the code was wrong, used, old or never asked for.
- The right code gives 256 random bits in a cookie: `__Host-` (HTTPS, this name alone), `HttpOnly`, `Secure`, `SameSite=Strict`. The computer
  keeps its SHA-256 in `data/phone/paired.json`. A slow hash adds nothing to a key that cannot be guessed.
- It is a file and not a table: a backup that is restored must not bring back a phone that was disconnected. The file is written before the
  app's own list changes, and one that was removed (`phone-setup -Remove`) forgets every phone at once, in a ChartLab that runs too.
- **Disconnect** refuses the next request and ends a stream that is open (live prices).
- `SameSite=Strict` holds the key back from the first page when another app opened it (the camera). The pairing page asks the server once
  from itself, which sends the key, and goes on to the app.

### 3. A closed list
- 73 `GET`s and four `POST`s that compute from their body and keep nothing (`/indicators/compute`, `/planner/equity-compare`, `/ledger/net-worth`, `/ledger/year-end`),
  by method and path. Anything else is a 403, and so is a new route until it is written there.
- The path that is matched is the router's own. The URL's would be cut at a `#` or `?` sent as `%23` or `%3F`, and could be read as a listed path
  while the router answers another.
- API answers at the door are `Cache-Control: no-store`. What the phone keeps on purpose is PH4's question.

### 4. What the page does there
- The pairing page leaves a mark in the phone's own storage, and the app reads it (`store/onPhone.ts`): it saves no settings and no layout, and
  shows one line in place of a view that is not for the phone. That is comfort. What is allowed is the server's alone.
- **Hide amounts** turned on there stays on there over a reload, by the rule of ADR 0254; the computer is not told.

### 5. The network is one script's business
- `scripts/phone_setup.py` is the only part that knows Tailscale. It signs in to nothing and keeps no key. It stops while *funnel* is on, never
  replaces another program's sharing, asks before the computer's name is published (HTTPS needs it), and reads the sharing back before it says it is done.
- Its commands and the JSON it reads were taken from Tailscale's source (`cmd/tailscale/cli/serve_v2.go`, `ipn/serve.go`,
  `ipn/ipnlocal/serve.go`, `ipn/ipnstate/ipnstate.go`; main, 2027-01-01), as its documentation could not be opened from here.

## Checked
- Every route the app lists, through the door: refused without a phone, and with one unless it is on the list.
- Every listed route, on a ledger with one of everything: the same status as on the computer, and a dump of `app.db` that did not change.
- The locks: another host, another origin, funnel, no key, a made-up one, a disconnected one, and a code that is wrong, used, late, or right
  after five wrong ones.
- The real server on two sockets, and a real browser: the cookie is taken, and the value on the phone is the value on the computer.
- **Not checked here:** Tailscale itself, and a real phone. Those are the demo's steps.

## Consequences
- Whoever does not run the script has the ChartLab of before.
- A phone that is held open shows the portfolio. Its own lock is the first lock; one of ChartLab's is a question of PH4.
- Another program that took port 8473 while ChartLab is closed would get the phone's requests. It would have to run on the user's own
  computer already, where it could read `app.db` itself.
- The pages are today's: small buttons, and a top bar wider than the screen. The frame is PH2's.
