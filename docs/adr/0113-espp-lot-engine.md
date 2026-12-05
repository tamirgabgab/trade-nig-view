# ADR 0113 — One lot engine for employee equity, with the ESPP over history (ES3)

- Status: Accepted (2026-12-05).

## Context
ES3a compares one purchase day; ES3c sweeps many (ADRs 0109, 0111). Neither is the user's plan: an ESPP buys every
offering for years, its lots are sold by a rule, and the income tax of a year is one bracket over every lot sold in
it, ESPP and RSU alike. The user chose "path B" (`docs/ES_PLAN.md`, the answers of 2026-12-05 before ES3 and ES4):
one shared lot engine, ES3 its ESPP source and ES4 its RSU source, taxed a year over all of them.

## Decision
- **The engine** (`backend/app/planner/equity_lots.py`): lots as arrays (`Lots`: kind, bar, shares, price paid,
  the 102 reference value, when its 24 months end, the 3(i) flag, the shekels spent). A source makes lots; the
  sale rules give each one a sale bar; `settle` taxes them.
- **The ESPP source** (`espp_lots`): back-to-back offerings of $L$ months from the plan's start. Price
  $E = (1-d)\min(S_\text{start}, S_\text{purchase})$, each date the last bar on or before it. Each month puts aside
  $c$ of that year's salary $M_y = M (1+g)^{y-y_0}$ (past years by the same growth), turned into the stock's
  currency at the purchase day's rate. The \$25,000 a calendar year of section 423 is counted at the offering's
  first price, for dollar stocks only; the excess is refunded. What is short of a whole share is carried (the last
  carry refunded), bought as a fraction or refunded.
- **Sales**: on the purchase day, at the end of the 24 months (under 3(i): the purchase day), after $N$ years, or
  kept; a sale is the first bar on or after its date, and a lot with none is valued on the last bar as if sold
  then, marked unsold.
- **Tax**: section 102's split $w = \min(\max(R-E,0), \max(G,0))$ from the 24 months' end, $w = \max(G,0)$
  before, $k = G - w$; 3(i): the discount is salary in the purchase year at that day's rate, the gain from $R$
  capital. Everything is in the stock's currency and turned into shekels at the sale day's rate (the user's
  change of ES_PLAN answer 10). A year's tax is
  $T_y = \text{year\_tax}(12 M_y, W_y, K_y) - \text{year\_tax}(12 M_y, 0, 0)$ with ES1's engine
  (`by_month=False`: National Insurance against the year's 12 ceilings, on by default), shared out per lot:
  income tax and insurance by $w_i/W$, capital tax by $k_i^+/K$, surtax by $(w_i+k_i^+)/(W+K)$. A capital loss is
  offset in its own lot at 25%. The unsold lots are a layer on the last bar's year, on top of its sales.
- **The index**: each lot's shekels in one symbol (SPY by default) on its purchase day, sold the same day,
  25% on the gain in its currency at the sale day's rate (no surtax).
- **API**: `POST /api/planner/equity-plan`, on the stock's daily bars with `adjusted=False` (split-adjusted, no
  dividends; said on screen); the bars before the Bank of Israel's dollar starts are left out. It returns the lots,
  every year from the first contribution, the summary, the four sale rules side by side and the value curve at
  each month's last bar (`settle` on the bars cut there). Milliseconds: no job.
- **The frontend**: the Equity tab's **ESPP plan** and **ESPP results** cards, kept in `chartlab.equity`, asked
  300 ms after the typing stops.
- **Verification**: hand vectors, a scalar golden model (`tests/golden/equity_lots_model.py`, a calendar walk and
  per-lot branches) at `rtol=1e-9` on every daily data set, and hypothesis properties: no lookahead (the bars cut at
  $t$ leave a prefix of the lots, every year closed before $t$'s year and every lot sold in one unchanged), the
  shekels kept, the limit, the lots' tax summing to the years'. Every rule stays `verified=False` (ES7).

## Consequences
- ES4 adds `rsu_lots` and the Together view; the ESPP's golden vectors do not move.
- Choices made here, not asked: a non-trading purchase day takes the last bar before it; a 3(i) lot's "24 months"
  is its purchase day; the 30-day-average option for the work part is not built; contributions are 0–50%.
- An offering still open on the last bar has not bought: its months are not in the plan (ES5's future adds them).
- The rate is the Bank of Israel's official series (`usd_ils_boi`), Yahoo's only when it is missing, unlike
  `planner.data.usd_ils`, which prefers Yahoo's market rate where it has one.
- Dividends are not modelled.
