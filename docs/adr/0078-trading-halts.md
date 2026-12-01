# ADR 0078 — Trading halts and LULD pauses: recorded from Alpaca's statuses, no fill during one, a badge while it lasts (E8)

- Status: Accepted (2026-12-01)

## Context
A US stock or ETF can be halted (news pending, a regulatory halt, a circuit breaker) or paused for five minutes by
the limit up–limit down bands (LULD). Nothing trades while it lasts, and it reopens with an auction, often far from
where it stopped. The backtester filled every order, stop and target at the bar's prices as if the symbol had traded
throughout. E8 of `docs/SECTORS_PLAN.md` asks for the halts from Alpaca's market data (the stream host as ever,
`stream.data.alpaca.markets`: `test_alpaca_safety.py` is unchanged). The user chose (2026-12-01): Alpaca only, the
delayed SIP feed of statuses when the free plan sends none on IEX, with the badge saying how late; no history, what
is recorded from now on; no fill during a halt, always on, in backtests and practice, each fill moved counted in the
run's note; a badge only ("Halted" or "LULD pause" with the reason and the time, "Resumed" for a few minutes) in the
watchlist row and the chart's legend; every US symbol of the universe, on a connection of its own.

## Decision
**The statuses** (`app/data/halts.py`)
- **Alpaca's status messages** (`{"T":"s","S","sc","sm","rc","rm","t"}`): a halt where the code is `2` (the NYSE's
  tapes) or `H` (Nasdaq's), a volatility pause where it is `P`; a resumption where it is `3` or `T`. Everything
  else (imbalances, a quotation resumption while trading is still halted) changes nothing. A halt is a **LULD
  pause** when its code is `P` or its reason is one (`M`, `LUDP`, `LUDS`). Its reason is the message's text (`rm`,
  else `sm`, else `rc`). Its time is the message's own (the SIP's), never this machine's clock.
- **Unverified against real messages here** (the cloud reaches no Alpaca host).
  `scripts/alpaca_auctions_probe.py` records the statuses on the user's machine in market hours; the constants
  change with its output if it disagrees.

**The recorder** (`app/data/halt_feed.py`, `app/data/cache/halt_cache.py`)
- **One connection of its own** to `wss://stream.data.alpaca.markets/v2/delayed_sip` (15 minutes late on the free
  plan; a second connection to the IEX feed the live prices use would be refused with 406), subscribing the
  statuses of every US stock and ETF in the universe; if the plan refuses so many symbols (405), every symbol's
  (`*`), of which the universe's are kept. It runs while the app runs with Alpaca's keys (not with `OFFLINE=1`),
  reconnects with a doubling delay, waits while another program holds the connection (406), and ends on a wrong
  key (402). The keys travel only in the login frame and are scrubbed from every error and log line.
- **Stored in the bar cache's file**, a row a halt: its start and end (the SIP's times; no end while open), kind,
  reason, and the last trade's price before it and the first after it. A new halt while one began less than a day
  before is still open extends it (a pause turned into a halt keeps its start and takes the newer reason); an
  older open one (its resumption never recorded, the app was closed) stays as it is and the new halt is a row of
  its own. A resumption ends the newest open halt.
- **The prices around a halt**: once it ended the SIP delay ago (16 minutes), two background calls to Alpaca's
  trades (`feed=sip`, a page of 100 each): the last price-setting trade before it since its UTC day began, and the
  first after it to its UTC day's end (`NaN` where none). They are read split-adjusted by the factor the official
  auctions (E7) store for that day, and dividend-adjusted by the day's factor where the bars are.
- **There is no history**: what is recorded is what the backtester knows.

**Where a bar meets a halt** (`BarFrame.halt`, `app/data/halts.place`)
- Each bar spans $[s_t, e_t)$: an intraday bar from its time for its interval (its session's close at most), a
  daily or longer bar from its first session's open to its last session's close. With a halt $[h_0, h_1]$ (one
  without a recorded resumption ends at its session's close):
  - **frozen**: $h_0 \le s_t$ and $h_1 \ge e_t$: nothing traded in the bar;
  - **held close**: $h_0 < e_t \le h_1$: the bar ended halted, its close is the last price before the halt;
  - **a gap inside**: $s_t < h_0$ and $h_1 < e_t$: the price jumped from $b$ (before) to $a$ (after) inside the
    bar; the first such halt of a bar is kept.
- **One optional column on the frame** (frozen, held close, before, after), attached by `BarService` with the
  order flow and the auctions, to every interval's bars, so the backtest, practice and replay read the same rows.

**The rule** (`app/backtest/engine.py`, always on where a halt is recorded)
- **A frozen bar trades nothing**: its open's orders and its stops wait for the next bar, its signals are not acted
  on (it brings no new price), and it is marked at its close.
- **A held close fills nothing at it**: the session end and the calendar fills of that close move to the next bar's
  open, the first price after the halt. An order decided flat at that close does not open over the position the
  moved fills opened.
- **A stop or a target a halt jumped over** (the last price before it on one side of the level, the first after it
  on the other) fills at the first price after it, not at the level.
- **A bar that opens in a halt needs nothing**: its open is the first trade after it.
- **Each fill moved is counted** (`Decisions.halted`), and the backtest, the watchlist run (each symbol) and
  practice say it in `halt_note`: "n fill(s) moved by a trading halt to the first price after it (none fills during
  one)"; null when none was.
- **Without a recorded halt nothing moves**: every existing run, capture and golden is unchanged.

**The badge** (`GET /api/halts`, `HaltBadge`)
- **`GET /api/halts`**: the recorder's state (`off` without keys or offline, `connecting`, `live`, `error` with its
  detail), the feed's delay in seconds, and each halt still open (begun in the last 16 hours) and each resumed in
  the last 5 minutes since its resumption came, in the order they began.
- **The frontend polls it every 15 seconds** (one query for every badge). The watchlist row shows "Halted", "LULD
  pause" or "Resumed" next to the symbol, the reason, the time and the delay in its title (and to a screen reader);
  the chart's legend shows the whole line. Nothing while the symbol trades.

## Verified
- **Hand vectors:** a status message as a halt, a pause or a resumption (each code, each reason, a bad time, other
  messages); each bar's span on 1m to 4h bars, a half day, daily, weekly and monthly bars; frozen, held close and a
  gap inside on each; an open-ended halt ending with its session.
- **A golden scalar model** sharing no code (`tests/golden/halt_models.py`): each bar's span and its four columns
  over two weeks with Thanksgiving and its half day, every interval, random halts.
- **The store:** begun, extended, ended, priced, read with the split factor, read with a dividend factor, a halt
  left open days ago neither extended nor ended by a new one, the recent halts for the badge.
- **The recorder on a fake connection:** the login, the subscription, the switch to `*` on 405, a wrong key, a
  connection held by another program, a dropped one opened again without the keys in any message, the pricing
  after the delay and its failure logged once.
- **The engine** by hand: an order waiting over a frozen bar, a stop not firing in a halt, a long and a short stop
  and a target jumped over (and not), a session ending halted, a calendar fill moved from a held close, an order
  decided at a held close not counted, no position opened over a moved entry, and an empty column changing nothing
  on 300 random bars.
- **Through the API** with the store filled by the test: the badges' list, a backtest entry moved off a halted day
  with its note, a practice order waiting for the halt, the watchlist run's note.

## Consequences
- + A backtest no longer fills where nothing traded, and says where a halt moved a fill.
- + A halted symbol is visible in the watchlist and on the chart while it lasts.
- − **No history**: halts before the app first ran with Alpaca's keys are unknown; a backtest over them is as
  before.
- − **A halt is missed while the app is closed**, and one whose resumption came while it was closed ends with its
  session (a halt over several days is cut to its first).
- − **15 minutes late** on the free plan: the badge says so.
- − **One gap a bar**: a daily bar of a day with several LULD pauses keeps the first's prices.
- − **The prices around a halt are split-adjusted by the auctions' factor of its day**: a day without a stored
  auction reads them unscaled, wrong after a later split until the auctions reach that day.
- − **The status codes are unverified** until the probe runs on the user's machine.

## Alternatives considered
- **The IEX feed's statuses** (live): the free plan sends none on IEX, and a second IEX connection is refused.
- **Reconstructing halts from gaps in the bars**: a quiet minute is not a halt, and a pause inside a bar leaves no
  gap.
- **Halts on the chart** (a band over the bars): more than the user asked for; the badge only.
- **A setting to turn the rule off**: a halt is a fact of the market, not a cost; always on.
