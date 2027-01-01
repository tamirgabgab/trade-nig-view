# Phase PH — the security review (PH4)

- Date: 2027-01-01. Scope: everything the phone added (PH1 to PH4): the door (`backend/app/phone/`), the setup script, the page that asks for the code, and what the phone keeps.
- Result: **nothing got through.** The phase's own findings on the way, and what stays a risk, are below.

## What is defended
| Thing | Where it could leak |
|---|---|
| The ledger and every amount | the door; the phone's storage; the list of open apps |
| Keys (Alpaca, Claude, Telegram), backups, the computer's files | any route that is not on the list; a path that climbs out of the page's folder |
| The computer's two other ports, which have no password | the private network, a wrong `serve` target |
| The ledger's contents | any write that passes |

## Asked of the door, over a raw socket
With a paired phone's own cookie unless it says otherwise, on the tests' server. Each got the answer in the last column and nothing else.

| Asked | Answer |
|---|---|
| No cookie, an empty one, a wrong key of the right length, the key with a letter more, the key under another name | 401, the same each time |
| Eight other `Host`s: the computer's own names, the name inside a longer one, with a user part, empty, none | 400 |
| A request the network marks as from the internet (`Tailscale-Funnel-Request`) | 403 |
| A `POST` with another origin, or with none | 403 |
| `PUT`, `PATCH`, `DELETE`, `POST`, `HEAD`, `OPTIONS`, `TRACE`, `CONNECT` and an invented method | 403 |
| Keys, backups, the phones' list, the API's description, the chat, diagnostics, the layouts, the agents | 403 or 404 |
| 24 ways to write a path so that the list and the router read it differently: `..`, `%2e%2e`, `//`, `%61pi`, `%2f`, `%00`, `;`, a backslash, capitals, an absolute address | 403 or 404 |
| Files outside the page's folder (`.env`, `/etc/passwd`, the build's stamp) | 404 |
| Headers that other proxies obey (`X-Original-URL`, `X-Forwarded-Host`, `X-HTTP-Method-Override`, `Forwarded`) | ignored |
| A web socket where a stream is | 403 |
| The computer's port by the phone's name | 400 |
| A code used twice; the right code after five wrong ones; a code of 100,000 digits | 403 |
| The same cookie after Disconnect | 401 |

`tests/api/test_phone_door.py` asks the same of **every route the app has**, read from the app, so a new one is covered; it compares `app.db` byte for byte before and after.

## What the phone holds
| What | Where | Ends |
|---|---|---|
| The key | a cookie no script can read (`HttpOnly`, `Secure`, `SameSite=Strict`, `__Host-`) | Disconnect; 90 days unused |
| What was read, amounts too | IndexedDB, only answers the door gives | seven days; the switch; Disconnect |
| The page and its files | the browser's cache storage: code, no answer of the API | Disconnect |
| The phone's settings (its chart, its choices, a copy of the computer's settings) | `localStorage` | Disconnect, since PH4 |

## Found in the phase
| Round | Found | Now |
|---|---|---|
| PH1 | The setup's remove left a phone connected to a ChartLab that was running | The running one forgets it too |
| PH1 | A Disconnect whose write to the disk failed came back after a restart | The disk is written first; when that fails nothing changed, and Settings says so |
| PH1 | Hide amounts could turn itself off on the phone | The phone's own switch, and since PH2 on at each opening |
| PH2 | The list of open apps shows an app's last picture, amounts included | Hidden each time the app is left |
| PH3 | Fields that looked live for the year's bank checks, the rules and a sale's answer; the door refused them, the screen did not say so | Read only there; the walkthrough changes every live field and no answer is a refusal |
| PH3 | The setup's "open it again" had the same exit code as a failure of `uv` | A code of its own |
| PH4 | After Disconnect the phone still held its copy of the settings | The page that asks for a code empties everything |
| PH4 | The switch that keeps nothing turned itself on again with a new pairing | It stays off |
| PH4 | A kept price could stand with no time beside it (the chart on the whole screen), or with another's (the watchlist) | The line stays, and counts the list's prices |

## What stays
1. **A phone held open** shows what the app shows. Android's lock is the lock; the amounts are hidden at each opening. A fingerprint for ChartLab was offered and left for later.
2. **A phone that is lost and off** holds up to seven days of answers, encrypted by Android with its lock and by nothing of ChartLab's, until it reaches the computer.
3. **Another device on the private network** reaches the door and nothing more: it has no key. Whoever takes over the Tailscale account can add a device, and still needs a code from
   the computer's screen.
4. **The computer's name** is public once HTTPS is on, as the setup says before it turns it on.
5. **Not done:** a test by someone else, and a look at Tailscale's own code.
