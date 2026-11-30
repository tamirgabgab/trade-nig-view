# ADR 0060 — Live prices: the IEX stream moves the forming bar and the watchlist (A3)

- Status: Accepted (2026-11-30)

## Context
The free plan's consolidated (SIP) data is 15 minutes behind (ADR 0042). Until now the chart's newest minutes were
Yahoo's, re-read once a minute, charts to the second stopped 15 minutes back, and the watchlist's prices came from the
daily bars. Alpaca also has a live stream, on IEX only: one venue with about 5% of the consolidated volume (ADR 0040).

The stream cannot be reached from the cloud session, so A3 measured first, as A2a and A2b did
(`scripts/alpaca_stream_probe.py`, run by the user 2026-11-30 at 10:23 New York on a paper account on Basic):

| Question | Measured |
|---|---|
| The `websockets` library under Windows Smart App Control | 17.4, its native module loads; already installed through yfinance, so no new dependency |
| A session | welcome, `{"action":"auth",...}` answers `authenticated`; a wrong key answers error 402 |
| The cap | 30 symbols subscribed; the 31st answers error 405 and the connection stays open |
| 20 s of 30 symbols | 485 trades of 28 symbols; two (JNJ, CVX) had none; every trade from venue `V` |
| A second connection to `iex` | error 406; the first lives on |
| `delayed_sip` beside `iex` | accepted: the limit is one connection a feed, not an account |
| `delayed_sip` alone | streams on Basic, exactly 900 s late, all venues |
| `sip` | error 409 |
| The multi-symbol snapshot | 31 of 31 symbols in one call, on `iex` and on `delayed_sip` |
| This machine's clock | about 4.5 s ahead of the exchange (the same offset on both feeds) |

## Decision
The user chose (2026-11-30): the closed minutes of the newest 15 stay Yahoo's and IEX moves only the forming bar's
price; charts to the second stay 15 minutes behind, all SIP; the watchlist streams up to 30 symbols (the chart's
first, then the list from its top) and takes a snapshot every 5 s for the rest; one round.

- **Why not an IEX tail:** IEX's volume is about 5% of the market's, so the volume bars of the newest 15 minutes
  would be a twentieth of their neighbours' (and VWAP, OBV and Volume SMA wrong, wherever they are computed over
  those minutes), and a thin symbol would have minutes without a bar. Yahoo's closed minutes carry the consolidated
  volume.
- **A tick** is a trade whose conditions all let it set the price, by A2a's `RULES` (ADR 0052): an odd lot or an
  average-price trade never moves a live price either. It is placed in its minute by **its own** time; what arrived
  when is compared on this machine's clock only. Trades after the close carry `regular=false` and move only an
  extended-hours chart.
- **The feed** (`app/data/live.py`, `app/data/providers/alpaca_stream.py`): one websocket to
  `wss://stream.data.alpaca.markets/v2/iex`, opened by the first page that subscribes and kept 45 s after the last
  one, so a reload does not reconnect (a second connection is refused while the first still counts). Every page
  names its symbols in order of importance; the ordered union is cut at 30: those are subscribed (the ones let go are
  unsubscribed first), the rest are read every 5 s from the multi-symbol snapshot (`feed=iex`) while a regular
  session is open, and only a trade of that session counts. A lost connection is opened again after 1 s, doubling to
  30 s; another holder of the stream (406) is named and tried again every 30 s; a wrong key (402) ends it; a symbol
  past the plan's limit (405) is said in the status and the connection lives on.
- **The keys** travel in the auth frame's body. The websocket library logs every frame at DEBUG, so its logger here
  never reaches DEBUG; an error or a status never quotes the frame, and the keys are scrubbed from any other text. The
  safety scan fails on a websocket to any host but the stream's (`test_alpaca_safety.py`).
- **Nothing live is stored.** There is no path from the feed to `bars.db`: the stored series stays SIP.
- **The bars** (`BarService._live_over`): the feed keeps the minutes of the last 20 built from its trades, and
  `/api/bars` lays them over Yahoo's provisional tail. A tail bar's high and low stretch to hold the trades of its
  span, and its close is theirs when the last of them came after Yahoo was read. A bar Yahoo has not served yet is
  added from the trades alone, without volume, until Yahoo serves it. Without a tail nothing is added: live bars
  straight after SIP's last one would hide the 15 minutes between them.
- **`GET /api/live?symbols=`**: server-sent events, one stream a page (no frontend library): `status`
  (`connecting`, `live`, `error`; which symbols are streamed and which polled) and `ticks` (each symbol's last tick
  since the previous event, at most four times a second). Without Alpaca it answers 204, which tells the browser's
  `EventSource` not to try again.
- **The chart:** a tick inside the last bar moves it in the chart engine (`setLastPrice`: close, and the high and low
  stretch), without reloading the bars; the legend shows the bar as drawn. The first tick past the last bar asks
  `/api/bars` for the newest page once: the backend builds the new bar, the frontend never invents one. Indicators
  are untouched: the backend computes them as before. Ticks are ignored on bars to the second, on a week or a
  month, on Heikin Ashi (its close is not a trade price) and in a replay; a daily bar moves only when it is the
  tick's New York date.
- **The watchlist** takes the prices once a second. A live price overrides the polled quote only for a
  regular-session trade no more than 15 minutes older than the poll (the daily bars are refreshed that often), and
  never one of a session before the quote's. The change is against the previous close: the quote's own when it is of
  the tick's session, else its last close, and then the day's range is left empty.
- **Stopping the server:** an open page holds the stream for ever, and uvicorn waits for open connections; the dev
  scripts pass `--timeout-graceful-shutdown 3`.

## Consequences
- The forming bar and the watchlist move with the market instead of once a minute, for US stocks and ETFs with the
  Alpaca keys set. Everything else is as before, and `OFFLINE=1` opens nothing.
- **An IEX-only minute can stand for up to about a minute.** A minute that closed before Yahoo served it is drawn
  from IEX's trades alone, without volume, until the next read of Yahoo's tail (at most once a minute) replaces it.
  This is a little more than "IEX moves only the forming bar"; the chart's label says so.
- **A thin symbol moves in steps.** In 20 s two of thirty large names had no trade on IEX; a quiet stock's live price
  can be minutes old, and then the polled quote stands.
- **Prices are one venue's.** A live price can differ by a cent or two from the consolidated last trade; SIP replaces
  it in the stored series 15 minutes later.
- **After the close** the watchlist can show IEX's last trade, not the closing auction's price, for up to 15 minutes:
  the daily bars it is compared with are refreshed that often, and until then the last trade is the newer of the two.
- **A trade older than a minute never moves a bar.** A new page is first sent every symbol's last known trade, which
  can be hours old; the chart takes only fresh ones, so a final bar keeps its close.
- **One stream a set of keys.** A second ChartLab on the same keys gets no stream and says why (the Live badge).
- **Indicators stop at SIP's last bar on an Alpaca minute chart**, as they have since A1 (ADR 0042): a compute
  request names its last bar (`before`), and the provisional tail is attached only to a request without one. The
  lines end where the faded bars begin, about 15 minutes back; whether they should run over the provisional bars is
  the user's to decide (found while closing A3, not changed here).
- **Not done:** a live spread (IEX's quotes are one venue's, not the NBBO); a live tail on charts to the second;
  `delayed_sip`'s stream (the catch-up from SIP by REST already replaces the provisional minutes).
