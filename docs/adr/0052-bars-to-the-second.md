# ADR 0052 — Bars to the second from SIP trades, and the trade rules learned from Alpaca's bars (A2a)

- Status: Accepted (2026-11-29)

## Context
Alpaca serves no bars shorter than a minute (`docs/ALPACA_PLAN.md`), so ChartLab builds 1s bars from the SIP trades
(`/v2/stocks/{symbol}/trades?feed=sip`). Not every trade may move a bar: an odd lot, an average-price or a late report
leaves the price alone, and an official open or close print is not volume. Each trade carries its tape (A = NYSE
listings, B = other exchanges' listings, both on the CTA plan's codes; C = Nasdaq listings, on the UTP plan's codes)
and its sale conditions. Alpaca's documentation of which conditions update a bar cannot be read from the cloud
session (DNS-blocked, also for WebFetch), and a table recalled from memory would be a guess. The user split A2 into
A2a (seconds) and A2b (quotes and the spread) and chose the intervals 1s, 5s, 10s, 15s and 30s, scrolling back day by
day to 2016, and the last trading day on the first open.

## Decision
- **The construction** (`app/data/seconds.py`): a trade sets the price only if **every** one of its conditions allows
  it, and counts in the volume likewise; a condition the rules do not know is `UNSEEN` = (not in the price, in the
  volume). For bars of :math:`\Delta` seconds the key of a trade is :math:`\lfloor \tau / (10^9 \Delta) \rfloor`; a bar
  exists only where a price-setting trade does (O, H, L, C of those trades in time order; V the sum of the volume
  trades of the key). The volume of a second without a price-setting trade is dropped: a bar is never made up. Pages
  are reduced one at a time (`partial`) and merged, so a second split across two pages comes out whole.
- **Alpaca's update flag** (`u`: `canceled`, `incorrect`, `corrected`) is one more condition, `u=<value>`, decided by
  the same rules.
- **The rules are learned, not recalled** (`app/data/trade_rules.py`, run on the user's machine over
  `scripts/record-alpaca.ps1`'s recordings, which stay out of git): Alpaca's own 1m bars are the reference model.
  - **The search:** a coordinate ascent per tape. Every (tape, condition) starts at (yes, yes); a single flip, or a
    pair, is kept when more fields match exactly (O, H, L, C to the cent, V exactly), until no flip helps.
  - **Undecided flags:** a flag whose flip alone changes no field takes UNSEEN's value, one flag at a time, unless
    that loses a field (an opening print and the official open at one price and time: one of them sets the open).
  - **Shared update flags:** `u=...` is Alpaca's flag, not the exchange's, so a flag decided on one tape holds on
    all three.
  - **Aliases:** two flags where each flip alone loses fields and both together do not. An alias takes the values
    the other tape of its plan decides; the verdict shows that as an exception.
  - **The pass criterion, fixed before each run:** every checked regular-hours minute matches on all five fields,
    and no unresolved alias involves conditions that trade together in regular hours.
- **The evidence (four runs, 2026-11-29).**
  - **Run 1:** fitted on 18 three-minute-window minutes; 4 of 12 checked minutes missed the volume. Most flags were
    left at their start value.
  - **Run 2:** the same fit, checked on AAPL's whole session and an hour of SPY and of BRK.B. 478 of 504 minutes
    matched. 23 misses came from average-price, QCT, contingent, prior-reference and cash trades still allowed to set
    the price; 3 from cancelled and corrected trades (the `u` field, then ignored).
  - **Run 3:** fitted on all of 2026-11-24, with `u` as a condition; checked on an hour of each symbol on
    2026-11-25. 181 of 182 minutes matched. The miss was a cancelled trade on tape B, a tape that had not met one;
    tape C had already learned that cancelled trades do not count.
  - **Run 4:** update flags shared by every tape; fitted on 2026-11-24, 2026-11-25 and the half day's close. Checked
    blind on an hour of each symbol on 2026-11-23: **180 of 180 minutes match on all five fields (PASS)**. Every
    fitted minute matches too, AAPL's 390-minute session included.
  - **The one exception:** tape B's opening print and official open carried the same size and price at SPY's open.
    Their volume flags take tape A's values (the print counts, the official open does not). No 1m bar depends on it.
- **The table** (`RULES`, 54 entries; Alpaca's names in the comments):
  - **Set the price and count:** the regular sale, the intermarket sweep, and the extended-hours trades (`T`).
  - **Count but never set the price:** odd lots, average price (`B` on CTA, `W` on UTP), QCT (`7`), contingent
    (`V`), derivatively priced (`4`), cash (`C`), prior reference (`P`), out of sequence (`Z`, `U`), cross (`X`), the
    opening and closing prints (`O`, `6`), and corrected records.
  - **Neither:** the official open and close (`Q`, `M`), and cancelled and incorrect records.
- **Fast first, the rest on demand** (the user: "very important that it is fast and the interface does not get
  stuck"). A whole session of a busy symbol cannot load fast on the free plan: AAPL's 2026-11-24 is 73 pages, and
  200 calls a minute make that at least 20 seconds.
  - **The first request** (`BarService._ensure_seconds`, apart from A1's `_ensure`) downloads the newest half hour
    SIP serves (`SECONDS_WINDOW_S`). Every minute after that, only the trades after the last cached second.
  - **Scrolling back** adds the half hour before, earlier in its session or at the end of the session before. A page
    passes half hours without trades (a quiet symbol), a session at most.
  - **The provider** asks five-minute slices four at once (`SLICE_S`, `PARALLEL`), within the token bucket: a busy
    half hour is a second or two instead of several seconds.
  - **A stale cache:** one of an older session, or refreshed more than a half hour ago, starts again from the
    newest half hour instead of downloading the gap; a quiet newest half hour walks back, a session at most, to the
    half hour that has trades.
  - **The hours:** regular hours only, and only seconds that ended before the free plan's 16-minute cut. Trades are not split-adjusted by Alpaca (`adjustment=split`
  is a 400 on trades), so the factor per day is the split volume of Alpaca's daily bar over its raw volume.
- **Where seconds appear:** `has_seconds` per symbol in `/api/symbols` (Alpaca's US stocks and ETFs); the seconds
  intervals head the minute menu; the chart and its indicators only (any other analysis on seconds is a 422).

## Consequences
- 1s to 30s charts for US stocks and ETFs, from the consolidated tape, with every regular-hours minute of four days
  rebuilt exactly against Alpaca's own bars.
- **Undecided flags are a known limit:** where the data never showed a condition deciding a bar, it does not set the
  price. In a rare case the one-second bar at 09:30:00 can open off the auction print. The 1m bars come from Alpaca and
  are not affected.
- **About 2.65% of the volume** (seconds that hold only odd lots or other trades that never set the price) is in no
  1s bar, so the seconds' volume sums to a little less than the minute's. Moving it onto the previous second is an
  open option.
- **A 1s chart opens on half an hour** (1,800 bars; 60 at 30s); the chart asks the older half hours as it is
  scrolled, or at once while it is not full, one page at a time, without blocking the rest of the interface.
- A new condition, or a new value of `u`, is UNSEEN until the recorder and `trade_rules` run again; the report shows
  any checked minute that holds a condition the fit never met.
- Quotes and the spread (A2b) and the live stream (A3) build on this path.
