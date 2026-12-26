# Phase ES — Employee equity: ESPP and RSU (plan)

- Status: **done**: ES0 to ES6 on 2026-12-05 (ADRs 0104, 0106, 0107, 0109, 0111, 0113, 0114, 0116 and 0118) and ES7, the check against the primary sources, on 2026-12-26 (ADR 0275). Planned 2026-12-04. Asked for by the user on 2026-12-04:
  - Model employees' equity benefits, mainly a high-tech worker's ESPP and RSU.
  - A symbol can be marked as the employer's ESPP stock or RSU stock. There is one such stock for each, because an
    employee works for one company.
  - **ESPP parameters:** the discount (15 %), the lookback (6 months) and the most taken from the gross salary (15 %),
    each one changeable.
  - **ESPP tax:** the discount is taxed at the marginal rate, and the rest of the gain is a capital gain. Section 102
    applies, and a sale before its period, such as a quick sale, pays more tax.
  - **RSU parameters:** the shares granted each year and for how many years.
  - **RSU tax:** the value received is taxed at the marginal rate, and the rest is a capital gain, under section 102
    with its two-year rule.
- Sources (searched 2026-12-04):
  - **Israel:** secondary sources only. They are tax advisers' and lawyers' guides, calculators and the press, listed
    at the end. The pages themselves could not be opened from this session, because the network blocks those hosts.
    ES0 reads the primary sources: the Ordinance, the Tax Authority's circulars and rulings, and the National
    Insurance rulings.
  - **US:** the section 423 rules come from the US Code (26 U.S.C. §423).
- Rules for every round:
  - **The tax rules:**
    - Every rule carries `verified=True/False` and its source, as `vehicles.FACTS` and `capital_gains.RULES` do.
    - What is unverified is said on screen and on the learn page.
    - Where the sources disagree, the choice is a form field, and its default is the user's decision.
  - **Calculations:** the full DUT harness on every calculation. That is hand vectors, a scalar golden model, and
    hypothesis properties including no lookahead.
  - **The guide:** `docs/guide` and `controls.json` for every control.
  - **The pipeline:** the cleanup pipeline (CLAUDE.md §9).
  - **The scope:** planning only, not advice. No broker, trustee or employer system is called.

## What the research found

### ESPP: the mechanics
These are plan terms. Section 423 bounds them for US plans.
- **The offering period:** commonly 6 months, sometimes 12–24 months with purchase dates every 6 months. Section 423
  allows up to 27 months.
- **The purchase price:**
  $P = (1-d)\cdot\min(S_\text{start}, S_\text{purchase})$
  with the lookback. Without it the price is $(1-d)\cdot S_\text{purchase}$. Section 423 sets $d \le 15\%$.
- **The contribution:** a % of the salary, set by the plan (often up to 15 %). It is deducted from the net pay over the
  period.
- **The limit:** section 423 caps purchases at \$25,000 a calendar year, valued at the offering start. This applies
  to US plans.
- **Leftover money:** the cash short of a whole share is carried to the next period or refunded. Some brokers buy
  fractions.

### RSU: the mechanics
- **A grant:** a number of shares, or a dollar value turned into shares at a reference price.
- **Vesting:** commonly 4 years, with a 1-year cliff and then quarterly or monthly, or annually.
- **Refresh grants:** often yearly, overlapping the earlier ones.
- **The price:** the employee pays nothing.

### Israeli tax: section 102, the capital-gains track with a trustee
This is the common track in high-tech. All of it is from secondary sources and unverified.
- **The split at sale** (102(b)(3), a listed company):
  - **The work-income part:** the average price of the 30 trading days before the grant, less what was paid. It is
    taxed at the marginal rate, and it is capped by the actual gain.
  - **The capital part:** the rest of the gain, taxed at 25 % (30 % for a ≥10 % holder).
  - **The surtax:** 3 % above 721,560 ₪ a year (2026, frozen in 2025–2027), plus 2 % more on capital income.
  - **For an RSU:** nothing is paid, so the work-income part is about the grant-time value.
- **The holding period:** 24 months from the grant/deposit with the trustee.
  - **A sale or withdrawal before it:** the whole gain is work income.
  - **The conflict:** the sources disagree on the start date. They give the grant, the deposit, the end of the grant's
    tax year, and for an ESPP "2 years from the offering start" or "from plan end".
- **The ESPP discount:** "always work income, even in the 102 trustee track".
  - **The conflict:** the sources disagree on what it is measured against: the 30-day average before the offering
    start, or the price at purchase.
- **When the tax is paid:**
  - The tax event is the earlier of the sale and the transfer from the trustee.
  - The trustee or employer withholds at sale, so there is no tax at vest in this track.
  - Capital losses offset only the capital part.
- **National Insurance and health:**
  - The capital part is generally exempt. This rests on rulings about the old section 102 (Mizrahi-Tefahot v. NII,
    "Haggai Katz").
  - On a work-income part, and on an early sale, the sources disagree.
- **Not under 102:** some ESPPs are under section 3(i) or payroll. There the discount is taxed as salary at purchase,
  and the gain from there is a capital gain.
- **A foreign share:**
  - The gain may be computed in dollars or in nominal or real shekels (sources disagree).
  - Phase M (M4) already models the foreign-currency rule and the "weak-currency loss = 0" choice, so ES reuses it.

### Income tax, 2026
- **Brackets** (secondary sources): monthly 10 % to 7,010 ₪, 14 % to 10,060, 20 % to 19,000, 31 % to 25,100, 35 % to
  46,690, 47 % to 60,130, then the 3 % surtax (50 %). The 20 % and 31 % brackets were widened for 2026.
- **The credit point:** 242 ₪ a month (frozen).
- **What the app has today:** no income-tax engine. It has purchase-tax brackets and the capital-gains rules, but no
  marginal tax, no credit points, and no surtax (`capital_gains.py:35` says so). ES needs one: the tax on a
  work-income part depends on the year's salary.

## Design

### The employer's stock
- **Where it is set:** in a new Planner tab, **Equity**. It holds one ESPP stock and one RSU stock, and they may be the
  same symbol.
- **Which symbols:** any symbol the app has, US or TA. Its prices come from the bars cache, and the dollar from the
  Bank of Israel's `usd_ils_boi` series.
- **Where it shows:** the chart and the watchlist mark the symbol with an "ESPP" or "RSU" badge.
- **Where it is saved:** in the Planner's saved state. It moves to `app.db` with Phase DEF.

### ESPP inputs
- **Salary:**
  - The gross monthly salary and its yearly growth.
  - The contribution % (0–15 %, the plan's maximum changeable).
- **The plan:**
  - The discount % (15).
  - The lookback, with its length in months (6). The offering length and the purchase dates follow from it.
  - The \$25,000 limit, on or off.
  - Fractional shares, or whole shares with the cash carried.
- **The tax track:** 102 capital with a trustee (the default), or 3(i)/payroll.
- **The sale rule:**
  - A quick sale at purchase.
  - At the end of the 102 period.
  - Hold N years.
  - Keep, valued at the end.
- **The period start:** offering start / purchase. The default is the user's decision.

### RSU inputs
- **The grants:**
  - Shares a year, or a dollar value a year turned at the grant's 30-day average.
  - For how many years they are granted.
- **Vesting:**
  - The years (4).
  - The cliff (12 months).
  - The frequency: monthly, quarterly or yearly.
  - A refresh each year, on or off.
- **The sale rule:**
  - Sell at vest.
  - Sell each lot when its 24 months end.
  - Hold N years.
  - Keep.

### The calculation
For each lot (an ESPP purchase, an RSU vest):
- Its cost, its 102 reference value, its 102 date, and its sale date and price.
- **The tax:**
  - The work-income part, at the marginal rate of that year's salary plus the part, with National Insurance and
    health as the user chooses.
  - The capital part at 25 % plus the surtax.
  - Everything, under the early-sale rule.
- **The net:** the net ₪ and $, and the yearly cash flows.

**Comparisons:**
- The same salary money put into the Market plan's mix (ESPP against the index).
- "Sell at vest and diversify" against "hold".
- The concentration risk: the share of the employer's stock in the total.

Worlds: history (every start), or simulated worlds of the stock and the dollar. They reuse M3's paths and the
background jobs of M8. The proceeds can flow into the Market plan as deposits, and on to Withdraw.

### Employee equity on the chart (ES3a, ES3b, ES3c; asked for by the user on 2026-12-04)
A quick "what if I had an ESPP, or RSUs, on this stock" on any symbol's chart, before the full Equity tab. The RSU,
the review of many tickers and the sweep were added the same day. It needs neither the
tax engine (ES1) nor the Equity tab (ES2): the rates are fields of its own panel.

**1. The indicator `espp_price`** (the registry, so the chart, the learn page and later ES3 share one Python
implementation):
- **Params:**
  - `discount` % (default 15, range 0–50).
  - `lookback_months` (default 6, range 1–60).
  - `source`: `close` (default), `open`, `hl2` $=\frac{H+L}{2}$, `oc2` $=\frac{O+C}{2}$. Only these four.
    `oc2` is local to this indicator; it is not added to `core.Source`.
- **The value** (a rolling window: every bar is a purchase day whose offering started $L$ months earlier):
  $P_t = (1-d)\cdot\min(S_{t-L},\,S_t)$
  - $S_{t-L}$ is the source of the last bar at or before the time $L$ calendar months before bar $t$. The day of the
    month is clamped to the month's end (31 Aug less 6 months is 28/29 Feb).
  - Every interval, intraday included, uses the same calendar-month rule on the bar's time.
  - Causal: $P_t$ reads bars $t$ and $t-L$ only. It is `NaN` until $L$ months of bars exist (the warm-up).
  - The history it needs is time-based, not a bar count. The round settles how `lookback` gives the months for each
    interval (an ADR).
- **The plot:** a dashed line of $P_t$ over the candles, and the band between $S_t$ and $P_t$ tinted lightly. The
  legend shows $P_t$ and the effective discount $1-P_t/S_t$ (at least $d$; more when the lookback helped).
- **The RSU reference line** (an option, off by default; `rsu_line` and `rsu_source`):
  $A_t$, the mean of `rsu_source` (the same four sources, default `close`) over the 30 trading days before bar $t$'s
  day, bar $t$'s day excluded, read from daily bars on every interval. It is the 102 work-income value of a grant on
  that day. A thin dotted line.
- **The harness:** hand vectors (the month-end clamp, a holiday at $t-L$, the warm-up), a scalar golden loop on all
  bars (`rtol=1e-9, atol=1e-12`), and hypothesis properties: `check_no_lookahead`, $P_t \le (1-d)\,S_t$, and
  $P_t$ falls as $d$ grows. There is no TA-Lib reference. A learn page `docs/indicators/espp-price.md`.

**2. The comparison: a regular buyer, an ESPP buyer and an RSU holder**, from one day $t_0$ (the purchase day and
the RSU's grant day alike):
- **Picking $t_0$:** an **Equity compare** panel in the chart's sidebar (beside Trade plan). "Pick on chart" and a click
  on a bar set $t_0$; a DateField beside it edits it; Esc cancels the pick. It is saved with the chart.
- **The costs per share:** the regular buyer pays $R_0 = S_{t_0}$; the ESPP buyer pays $E_0 = P_{t_0}$. Both use the
  indicator's source.
- **The gross gain at a later bar $t$:** $g_r = S_t - R_0$ and $g_e = S_t - E_0$.
- **The tax** (capital rate $c$, default 25 %; marginal rate $m$, default 47 %; both fields on the panel; a button
  "From my salary" joins after ES1):
  - **The regular buyer:** $\text{net}_r = (1-c)\,g_r$. A loss is offset at $c$ (the user's choice): the net loss is
    $(1-c)$ of it.
  - **The ESPP buyer**, with the work-income part $W = S_{t_0} - E_0$ (answer 9: the whole discount, the lookback's
    gain included):
    - **Before the 24 months:** a gain is all work income, $\text{net}_e = (1-m)\,g_e$. A loss is offset at $c$.
    - **After the 24 months:** the work part is capped by the gain, $w = \min(W, \max(g_e, 0))$, and the rest
      $k = g_e - w$ is capital (a capital loss is offset at $c$):
      $\text{net}_e = g_e - m\,w - c\,k$.
  - **The 24 months' start** is a selector on the panel:
    - **The purchase day $t_0$** (the default). In Israel the 102 trustee period runs from the deposit with the
      trustee, and an ESPP's shares are deposited when they are bought (user's decision, 2026-12-04).
    - **The offering start $t_0 - L$.** This is the US way: a qualifying disposition under §423 needs more than 2 years
      from the offering (grant) date, and also more than 1 year from the purchase. The option moves only the date;
      the US tax amounts are not modelled.
  - Every rule here is `verified=False` until ES7, and the panel says so.
- **The RSU holder** (a gift: the discount is 100 %, there is no lookback):
  - **The grant value** $A = A_{t_0}$, the 30-day mean above. The holder pays nothing.
  - **Vesting** (a selector): none (the default: a theoretical gain, sellable at once), or one lot vesting $V$ months
    after $t_0$ ($V$ default 12, range 0–48). Until it vests, the RSU line is dashed and marked "Unvested". A full
    vesting schedule is ES4's.
  - **The tax** (102, as ES_PLAN's rules): the 24 months run from the grant $t_0$, the day of the deposit with the
    trustee.
    - **Before them:** all of it is work income, $\text{net}_u = (1-m)\,S_t$.
    - **After them:** the work part is $w = \min(A, S_t)$ at $m$, the rest $k = S_t - w$ at $c$:
      $\text{net}_u = S_t - m\,w - c\,k$.
  - **In %:** of the grant value, where 100 % is $A$. The gross is $S_t / A$, so more than 100 % means the share rose
    since the grant. The net is what is left after tax, as a % of $A$: about 53 % at $S_t = A$ before the 24 months.
- **Per share, or the same amount** (a switch; per share by default): with the same amount $X$ (default 10,000 in
  the symbol's currency), the regular buyer holds $X/R_0$ shares, the ESPP buyer $X/E_0$, and the RSU holder a grant
  of $X$, that is $X/A$ shares (fractions allowed). The money columns scale; the % do not.
- **The units** (a switch): \$ per share in the symbol's currency (no exchange rate; ES3 does shekels with M4's rule),
  % (regular against $R_0$, ESPP against $E_0$), or the annual % as a CAGR $(1+R)^{365/\text{days}}-1$, shown from
  30 days held. Gross or net is a second switch. The defaults: net, %.
- **The break-even of $p$ %** ($p$ default 0, range −50 to 500; gross or net): the price $x$ above which the ESPP
  buyer earns more than $p$ % on $E_0$.
  - **Gross:** $x = E_0(1+p)$.
  - **Net, before the 24 months:** $x = E_0\left(1 + \frac{p}{1-m}\right)$ for $p \ge 0$, and
    $x = E_0\left(1 + \frac{p}{1-c}\right)$ for $p < 0$.
  - **Net, after them:** for $p < 0$ as before; if $pE_0 \le (1-m)W$ then $x = E_0 + \frac{pE_0}{1-m}$; else
    $x = E_0 + W + \frac{pE_0 - (1-m)W}{1-c}$.
  - **The RSU's line** (a switch): the price $x$ above which the holder keeps more than $q$ % of the grant value
  ($q$ default 100, range 0–1000): gross $x = qA$; net before the 24 months $x = \frac{qA}{1-m}$; net after them,
  $x = \frac{qA}{1-m}$ if $qA \le (1-m)A$, else $x = A + \frac{qA - (1-m)A}{1-c}$.
- **The same line for the regular buyer** is an option on the panel: $x = R_0(1+p)$ gross, or
    $x = R_0\left(1 + \frac{p}{1-c}\right)$ net.
  - The net line is a step that drops on the 24 months' date.
- **On the main chart** (series primitives, nothing drawn on the DOM):
  - A vertical line at $t_0$ ("Buy").
  - The lookback window from $t_0 - L$ to $t_0$ shaded, and the bar that gave the min marked.
  - Horizontal lines from $t_0$ onward at $R_0$ ("Regular cost"), $E_0$ ("ESPP cost") and $A$ ("RSU grant
    value").
  - A vertical line on the vesting day, when one is set ("Vest").
  - A dashed vertical line on the 24 months' date ("Capital track").
  - The break-even line.
- **A pane below:** the regular, the ESPP and the RSU line (a toggle for each) from $t_0$ to the last bar in the
  chosen unit, the gap between them
  tinted, a zero line and the 24 months' date.
- **A card in the panel**, at the crosshair's bar (or the last bar):
  - A column each for Regular, ESPP and RSU: cost, value, gross and net in \$ and %, and the annual % (none for the
    RSU, whose cost is 0).
  - The days held and the tax track (before or after the 24 months, with its date).
  - The ESPP's advantage in \$ and percentage points, and the break-even price.
- **The calculation** is one pure Python function (`equity_compare`) behind an endpoint, so ES3, ES3c and ES4 reuse it. The tests:
  hand vectors for each track, for a loss and for the RSU's capped work part, a scalar golden model, and properties: the break-even round trip
  ($\text{net}(x) = pE_0$), the net rising with $S_t$, and the net never above the gross on a gain.
- Planning only, not advice: the panel says so with the "not verified" note.

**3. The Tickers tab (ES3b): dropped by the user on 2026-12-05.** A table over many tickers gives one number a
ticker, not a continuous axis; the employee's question is about the employer's stock, which the sweep (ES3c) answers.
The design below is kept for the record only; ES3c builds the $t_0$ sweep engine itself.
- **The tickers:** a typed list (with Symbol search's completion), a saved watchlist, and the employer's ESPP and RSU
  stocks once ES2 has set them (first in the table). Up to 50, run as a background job with progress and Cancel
  (M8's jobs). A ticker with no bars is fetched through the cache within the rate limits; one that fails gets a row
  with its reason.
- **The parameters:** the panel's own (discount, lookback, sources, rates, track, vesting, $p$, $q$, gross or net).
- **Two modes:**
  - **One day:** the same $t_0$ for all, or "N months ago". A row per ticker, valued at its last bar.
  - **Every purchase day:** each $t_0$ in the last $N$ years (default 5) sold after $H$ months (default 24, the
    capital track), every $t_0$ with $t_0 + H$ inside the bars. The row shows the median of each result column.
- **The columns** (each sortable):
  - The price now, $R_0$, $E_0$, the effective discount and $A$.
  - The net % of Regular, ESPP and RSU (the RSU as a % of the grant value), and the ESPP's advantage over Regular in
    percentage points.
  - The annual % of each buyer, the break-even price of $p$ %, and its distance from the price now in %.
- **A row's click** opens that ticker's chart with the panel at the same $t_0$.
- **The tests:** the job against the one-ticker function (the same numbers), the median of a hand-made set of days,
  and no network (recorded bars).

**4. The Sweep tab (ES3c):** one or two parameters stepped over a range, every case computed, and the spread shown.
- **What can be swept** (the rest stays as the panel sets it):
  - **The purchase day $t_0$:** a from–to range, stepped by $x$ (default 5; the unit a selector: trading days,
    calendar days or months).
  - **The sale:** a selector, "the same holding $H$" (the default: each purchase is sold $H$ after it) or "one sale
    day" (every purchase sold on the same day, e.g. today). $H$ (or the sale day) can itself be swept, by the same
    step.
  - **The marginal rate $m$:** default 31 %–50 % by 1.
  - **The RSU's vesting $V$:** default 0–48 months by 3.
  - Every range and step is a field.
- **One parameter** gives a histogram; **two** give a heatmap (the first on x, the second on y, the colour the
  metric, on the diverging blue/orange palette around 0) and a histogram of all its cells.
- **The metric** (a selector): by default the ESPP's advantage over Regular, net, in percentage points. It can also
  be:
  - Each buyer's net %.
  - Each buyer's annual %.
  - The RSU's advantage over Regular in money, with the same amount $X$.
  - The value in the symbol's currency.
  - Who won. The histogram then counts the wins.
- **Around the histogram:**
  - **A line of the metric against the swept value** above it. It shows when the ESPP won, and the step on the 24
    months' date.
  - **The statistics:** median, mean, P10 and P90, the best and the worst, the share of cases above 0, and the count.
  - **A click** on a bar lists its cases, and a case (or a point, or a heatmap cell) sets $t_0$ and $H$ on the
    Compare tab and on the chart.
  - Cases that cannot be computed are skipped and counted ("12 skipped"): a sale after the last bar, or a sale
    before the vest.
- **The employer's stocks:** when ES2's ESPP and RSU stocks differ, a selector between the two (the chart's symbol
  otherwise); no typed list or watchlist (ES3b was dropped, 2026-12-05).
- **The size:** up to 20,000 cases a ticker (a full heatmap, about 250 purchase days × 60 holdings), vectorised, in
  a background job (M8's) with progress and Cancel. Above that, a message proposes a larger step.
- **The engine:** ES3c builds the $t_0$ sweep (once planned as ES3b's "every purchase day" mode) and generalises it to
  $H$, $m$ and $V$: the series shared by every case computed once a ticker, each case a slice of them.
- **The tests:**
  - The sweep against a loop of the one-case `equity_compare` (the same numbers).
  - The statistics against numpy, and the histogram's counts summing to the cases.
  - A hand case with the step on the 24 months' date.
  - No network.

## Rounds

| Round | Content | Size | Model |
|---|---|---|---|
| ES0 | **The rules, from the secondary sources already gathered** and the user's answers. These are the conflicts' defaults:<ul><li>The 102 split.</li><li>The 24 months.</li><li>The early-sale rule.</li><li>National Insurance and health.</li><li>The dollar as in M4.</li><li>2026 brackets, credit points, surtax.</li></ul>It writes `equity_rules.py` facts, every one `verified=False` with its source, plus the learn pages' skeletons and an ADR. Reading the primary sources moved to ES7 (user's decision, 2026-12-04). Done 2026-12-05 (ADR 0104). | M | Opus 5.5, high |
| ES1 | **An income-tax engine:**<ul><li>Brackets by year (2022–2026 from the official tables, 2027 frozen, the CPI from 2028).</li><li>Credit points.</li><li>The surtax on work and on capital.</li><li>National Insurance and health with their ceilings.</li><li>The marginal tax of an added amount.</li></ul>Pure functions, the full harness, and hand vectors computed by hand (the booklets have no worked examples). Done 2026-12-05 (ADR 0106). | M | Opus 5.5, high |
| ES2 | **The employer's stock and the Equity tab's frame:**<ul><li>Picking the ESPP and RSU symbols.</li><li>The badges on the chart and watchlist.</li><li>The salary inputs.</li><li>The guide entries.</li></ul> Done 2026-12-05 (ADR 0107). | S–M | Sonnet 5.5, high |
| ES3a | **Employee equity on the chart:**<ul><li>The `espp_price` indicator: the rolling lookback price, four sources, the tinted band, the RSU's 30-day reference line as an option.</li><li>The Equity compare panel: one day picked on the chart; Regular, ESPP and RSU; per share or the same amount; gross and net; \$ / % / annual %.</li><li>The 102 tax per share (the ESPP's 24 months from the purchase or the offering start, the RSU's from the grant), the RSU's vesting option, the break-even of $p$ % and the RSU's $q$ %.</li><li>The markers on the chart, the pane and the card.</li></ul>The full harness; the learn page and the guide. Done 2026-12-05 (ADR 0109). | L | Opus 5.5, high |
| ES3b | ~~Many tickers~~: **dropped** (user's decision, 2026-12-05); its $t_0$ engine moved to ES3c. | — | — |
| ES3c | **The sweep:** the Sweep tab: $t_0$, the holding $H$ or the sale day, $m$ and $V$ stepped (default every 5 trading days); one parameter → a histogram with the metric's line and the statistics, two → a heatmap; a click opens a case; the employer's two stocks with a selector; up to 20,000 cases a ticker in the background job; it builds the sweep engine (ES3b's, dropped). Done 2026-12-05 (ADR 0111). | M–L | Opus 5.5, high |
| ES3 | **ESPP:**<ul><li>Offerings over history, the lookback price, contributions, the \$25,000 limit, the leftover cash.</li><li>The lots.</li><li>The 102 and 3(i) tax.</li><li>The sale rules (quick sale, at 24 months, hold).</li><li>A table per lot and a summary: net ₪, the tax, the effective rate, against the index.</li></ul>Golden scalar model and properties. Done 2026-12-05 (ADR 0113). | L | Opus 5.5, high |
| ES4 | **RSU:**<ul><li>Grants, vesting with cliff and frequency, refreshers.</li><li>The lots.</li><li>The 102 split and the early-sale rule.</li><li>Sell at vest against each lot's 24 months against hold.</li></ul>The same harness. Done 2026-12-05 (ADR 0114). | L | Opus 5.5, high |
| ES5 | **Worlds and the plan:**<ul><li>History and simulated worlds of the stock and the dollar.</li><li>The concentration risk.</li><li>"Diversify" against "hold" with bands.</li><li>The proceeds into the Market plan and Withdraw.</li><li>Background jobs with progress.</li></ul> Done 2026-12-05 (ADR 0116). | L | Opus 5.5, high |
| ES6 | **The close:**<ul><li>The learn pages ("ESPP", "RSU", "Section 102").</li><li>The guide and screenshots.</li><li>A review of the phase against the rules.</li><li>The combined demo.</li></ul> Done 2026-12-05 (ADR 0118). | M | Sonnet 5.5, medium |
| ES7 | **The primary sources (later):**<ul><li>A script for the user's machine saves the pages of section 102, the Tax Authority's circulars and rulings, the National Insurance rulings and the official 2026 tables.</li><li>Each rule is checked against them and set to `verified=True`, or changed with an ADR and the user's decision.</li><li>The screens' and learn pages' "not verified" notes are updated.</li></ul> Done 2026-12-26 (ADR 0275): read from the session, with no script. | M | Opus 5.5, high |

Order: ES0 first; every number of ES1, ES3 and ES4 rests on its rules. ES7, the check against the primary sources, comes after ES6 and may run any time later. ES1 comes before ES3 and ES4. ES2 can run
alongside ES1. ES3a needs only ES0; ES3c follows ES3a (ES3b was dropped, 2026-12-05); both come before ES3, which reuses the indicator and `equity_compare`.

## Questions for the user before the rounds
1. Where: a new Planner tab **Equity** (recommended), or a view of its own?
2. The track: the 102 capital track with a trustee as the default, with 3(i)/payroll as an option (recommended)?
3. The ESPP's 24 months: counted from the offering start, or from the purchase (until ES0 settles it)?
4. The marginal rate: from the salary through the full tax engine (ES1, recommended), or one rate typed by hand?
5. National Insurance and health on the work-income part: charged, not charged, or a choice?
6. RSU grants: in shares a year, or in dollars a year turned into shares?
7. The \$25,000 limit: modelled (US plans), or left out?
8. ES0's reading: from your machine (the hosts are blocked here), or should the environment allow the Tax Authority's
   and the advisers' hosts?

## Secondary sources read (2026-12-04)
- Bizportal: [options and RSU, early sale](https://www.bizportal.co.il/guides/news/article/20038375),
  [the 102 calculator](https://www.bizportal.co.il/additives/324/options-rsu-tax-2026.html)
- [hozer.co.il: section 102](https://hozer.co.il/section-102)
- [israeltax.org: options under 102](https://israeltax.org/he/mas-khavarot/startapim/optsiout-102.php)
- [vtaxlaw: options and RSU](https://www.vtaxlaw.co.il/practice-areas/income-tax-international/options-taxation-executive-compensation),
  [2026 brackets](https://www.vtaxlaw.co.il/insights/tax-regulation-news/income-tax-brackets)
- [over-vashav: RSU, the period from grant](https://over-vashav.co.il/blog/rsu-optzyot-hightech-mas)
- [xnes: 102 tax rulings](https://www.xnes.co.il/esop/taxdecisions/)
- capitax:
  - [trustee deposit](https://www.capitax.co.il/content/2/827)
  - [National Insurance, "next to 102"](https://www.capitax.co.il/content/2/2622)
- [Rapoport: 102 and National Insurance, Mizrahi-Tefahot](http://www.rapoport.co.il/%D7%94%D7%9B%D7%A0%D7%A1%D7%94-%D7%9E%D7%9E%D7%99%D7%9E%D7%95%D7%A9-%D7%90%D7%95%D7%A4%D7%A6%D7%99%D7%95%D7%AA-%D7%9C%D7%A2%D7%95%D7%91%D7%93%D7%99%D7%9D-%D7%9E%D7%9B%D7%97-%D7%A1%D7%A2%D7%99%D7%A3-102-%D7%94%D7%99%D7%A9%D7%9F-%D7%90%D7%99%D7%A0%D7%94-%D7%97%D7%99%D7%99%D7%91%D7%AA-%D7%91%D7%93%D7%9E%D7%99-%D7%91%D7%99%D7%98%D7%95%D7%97-%D7%9C%D7%90%D7%95%D7%9E%D7%99--%D7%91%D7%A0%D7%A7-%D7%9E%D7%96%D7%A8%D7%97%D7%99-%D7%91%D7%A0%D7%A7-%D7%98%D7%A4%D7%97%D7%95%D7%AA-%D7%A0-%D7%94%D7%9E%D7%95%D7%A1%D7%93-%D7%9C%D7%91%D7%99%D7%98%D7%95%D7%97-%D7%9C%D7%90%D7%95%D7%9E%D7%99.htm)
- [KPMG: taxing equity rewards](https://kpmg.co.il/media/jokh1imp/מיסוי-תגמולים-הוניים_מעוצב.pdf)
- English guides:
  - [NASPP: section 102 pitfalls](https://www.naspp.com/blog/israel-section-102--equity-plan-pitfalls-to-avoid)
  - [NASPP: hiring in Israel](https://www.naspp.com/blog/hiring-in-israel--how-section-102-shapes-equity-compensation)
  - [Mysachar: 2026 guide](https://mysachar.co.il/articles/en/stock-options.html)
  - [IsraelLaw.info](https://israellaw.info/articles/stock-options-rsu-tax-israel)
  - [rsu-calculator.com](https://www.rsu-calculator.com/guide)
- Brackets and surtax: [cheshbonai: surtax](https://cheshbonai.co.il/glossary/surtax),
  [dailymagazine: 2026 brackets](https://dailymagazine.co.il/income-tax-brackets-2026/)
- US: [26 U.S.C. §423](https://uscode.house.gov/us/usc/t26/s423/),
  [Findlaw: designing a 423 ESPP](https://corporate.findlaw.com/corporate-governance/designing-and-implementing-a-section-423-espp.html)

### Answers (2026-12-04)
Choices where the sources disagree are defaults until ES0 checks them, and each stays a field on the form.
1. **Where:** a new Planner tab, **Equity**.
2. **The track:** the 102 capital track with a trustee by default, with 3(i)/payroll as an option.
3. **The ESPP's 24 months:** counted from the purchase day, when the shares are deposited with the trustee
   (changed by the user on 2026-12-04, with ES3a; it was the offering start). The offering start stays an option on
   the form, as in a US §423 plan.
4. **The marginal rate:** from the salary, through the full tax engine (ES1).
5. **National Insurance and health on the work-income part:** a choice on the form, charged by default. The capital
   part is never charged.
6. **RSU grants:** in shares a year by default, or in dollars a year turned into shares.
7. **The \$25,000 limit:** modelled, on by default.
8. **The primary sources:** read later, in ES7, from the user's machine. ES0 to ES6 use the secondary sources with
   every rule `verified=False` (user's decision, 2026-12-04, changed the same day from reading them in ES0).
9. **The ESPP's work-income part** (a conflict in the sources): measured against the price on the purchase day, less
   the price paid. That is the whole discount, the lookback's gain included. The 30-day average before the offering
   start stays an option on the form.
10. **The dollar** (a conflict in the sources): the capital gain is computed as M4 does for a foreign share,
    including "weak-currency loss = 0".

Order (user's decision, 2026-12-04, changed the same day): all of Phase ES first (ES0 to ES6), then all of Phase DEF.
ES formats every number with `format(value, kind)` from `components/formatNumber.ts` (UX4, ADR 0105), not with the
old helpers, and follows the 2-decimal rule (CLAUDE.md §5); text the backend writes uses `app.display.fmt`.

### Answers (2026-12-26, before ES7)
| Question | Answer |
|---|---|
| A dollar share's cost: by the dollar, as today, or by the CPI, the law's general rule? | **A choice on the form** and in Settings › Equity, the dollar by default: no existing number moves. |
| The form's two choices against the official rule (no National Insurance; an ESPP's 24 months from the offering's start) | **Kept, with a short note** to whoever picks them. Saved plans keep working. |
| The second ESPP track's name | **"No trustee, section 102(c)"** and not "Section 3(i)"; the numbers and the stored value stay. |
| The Planner's other "not verified" tax facts | **Checked too.** |
| A study fund's tax above its ceiling | **The real gain by default**, and a strict switch in Settings › Tax for the nominal one. |

### Answers (2026-12-05, before ES3a implementation)
| Question | Answer |
|---|---|
| The history of $L$ months for `espp_price` | The chart's whole history (`WHOLE_HISTORY`, as OBV and `prev_hlc`): the endpoint already loads every bar. An interval with less than $L$ months of bars (1m, usually) shows `NaN`, honestly. The RSU line reads daily bars on every interval, as the plan says (ADR 0109). |
| "From my salary" | Now: the salary from ES2's store (`chartlab.equity`) and the marginal rate of this year from `POST /api/planner/income-tax`, written into the $m$ field (still editable). Off, with the reason, without a salary. |
| Where the panel's state is saved | In the chart's layout: an optional `equity_compare` of `LayoutChart`, with no schema version change. |
| Splitting the round | No: the whole of ES3a in one session. |
| The panel and the indicator | The panel has its own fields (discount, lookback, sources), saved with the chart; the endpoint runs the same Python. Its markers work without the indicator on the chart; "Add to chart" adds `espp_price` with the panel's values. |

### Answers (2026-12-05, before ES3 and ES4)
ES3 and ES4 run in one session on **one shared lot engine** (path B): ES3 builds its ESPP source, ES4 adds the RSU
source, and the income tax is computed a year over every lot together, so the work-income parts of ESPP and RSU
lots sold in the same year push the bracket up together.

| Question | Answer |
|---|---|
| Where | The Equity tab keeps its stock and salary cards on top; under them, sub-tabs **ESPP**, **RSU** and **Together** (ES3 adds ESPP, ES4 adds RSU and Together). |
| The time | History only: from a start date to the last bar; what is unsold is valued on the last bar. Simulated worlds and the future stay ES5's. |
| Saving | In the browser's Equity store (`chartlab.equity`), beside ES2's stock and salary; to `app.db` with Phase DEF. |
| Running | Automatic on every change, a plain request debounced 300 ms (as ES2's tax line); no background job (ES5's). |
| The offerings | Back-to-back offerings of $L$ months (the lookback, 6) from the first offering's start; a purchase at each one's end at the `espp_price` price. A day with no trading takes the last bar before it, as the indicator does. |
| The contribution | A % of the gross monthly salary (15 by default, up to the plan's maximum), accumulated in shekels without interest, converted to dollars on the purchase day at the Bank of Israel's rate. |
| The \$25,000 limit | As section 423: the shares bought in a calendar year times the market price at their offering's start (no discount) at most \$25,000; what it does not buy is refunded in shekels, untaxed. On by default (answer 7). |
| The leftover short of a whole share | A choice; by default whole shares and the leftover carried to the next offering (refunded after the last); fractional shares or an immediate refund the other options. |
| 3(i) | The discount is salary of the purchase month, taxed in the purchase year (at that day's rate); the gain from the purchase price on is capital, with no 24 months (`track_3i`). 102 stays the default. |
| The ESPP's 24 months | From the purchase day (answer 3), the offering start an option, as on the Equity compare panel. |
| Shekels | **Changed (2026-12-05):** the whole split in the stock's currency (as ES3a: $w$ and $k$), both parts converted at the sale day's rate. M4's indexation (answer 10) is not applied to ESPP and RSU lots; `foreign_share`'s choice records the change. |
| National Insurance and health | Charged on the work-income part by default (answer 5), a choice; a year's work parts are measured against the year's twelve ceilings (`year_tax(by_month=False)`). |
| The RSU's grants | The same grant every year (shares, or dollars turned into shares at the grant's 30-day mean, answer 6), for $N$ years, on the start date's anniversary; each grant vests on its own schedule and they overlap. |
| Vesting | Four years, a 12-month cliff (the cliff's tranches vest at once), then quarterly; the years, the cliff (0–24 months) and the frequency (monthly, quarterly, yearly) are fields. |
| The sale rules' defaults | Both at the end of the 24 months (an RSU lot vesting after its grant's 24 months is sold at the vest); a quick sale (at the purchase or the vest), hold $N$ years, and keep are the other choices. |
| An unsold lot | Net as if sold on the last bar (before or after its 24 months), marked "Unsold"; not in the yearly cash flow; the summary shows it apart. |
| The tax per lot | A year's tax over all its lots (`added_tax` on the year's salary) is split pro rata in each kind: the income tax and National Insurance by the lot's share of the year's work income, the capital tax by its share of the capital gains, the surtax by its share of both. The lots' sum is the year's tax. |
| Capital losses | Each lot alone, as ES3a: a lot's loss is offset at the capital rate (25 %), not pooled or carried. |
| Past salaries | This year's salary moved back (and forward) by the yearly growth: $S_y = S\,(1+g)^{y-\text{now}}$, ES2's `yearSalary`. |
| Against the index | One symbol in a field, SPY by default: the same shekels on the same days (the ESPP's contributions on the purchase days; the RSU's net at the vest), sold with the lot, the gain in its currency at 25 % converted at the sale day. |
| What is shown | A lot table, a summary, a yearly cash flow and a value-over-time chart (the plan's net against the same money in the index, and the tax a year). |
| The currency | Shekels everywhere; the lot table also shows the stock's prices in its currency and the sale day's rate. |
| The sale rules side by side | A small table in the summary: every rule on the same lots (net, tax, effective rate), the chosen one marked. |
| The start | 1 January five years ago by default, a date field for each plan. |

### Answers (2026-12-05, before ES5)
| Question | Answer |
|---|---|
| What a world covers | History, then the future: the plan runs from its start; until the last bar it reads the real history, after it drawn months (M6's splice) to the horizon. The ESPP's offerings and the RSU's grants go on into the future; the lots already bought or vested stay as they were. |
| The horizon | A field, **Years** from the plan's start (the earlier of the first offering and the first grant), 10 by default; what is unsold then is valued on its last day. |
| The model | Both, a selector (as M3): **bootstrap** by default, blocks of 12 months of the stock's, the index's and the dollar's shared history, so their correlation is kept as it was; or **a model** (correlated lognormals), each one's mean and volatility and their correlations estimated from the same history, the stock's mean and volatility editable. |
| The stock's mean | **The index's**: the stock's expected monthly growth above the index's is taken out of its months before they are resampled or modelled, so a stock that won does not keep winning by construction; its volatility and its beta stay. |
| How many worlds | 1,000 by default (10 to 10,000), seed 1; world $i$ depends on the seed and $i$ alone. |
| Every start (history) | The plan moved by whole months over the stock's history, each start in its own real years: the salary moved back by the growth (ES3), the tax tables of those years (before 2022 the 2022 table). Only starts whose horizon ends by the last bar. |
| Diversify against hold | **Diversify:** each lot is sold by its plan's sale rule (by default at the end of the 24 months), and its net goes into the index of Both plans (SPY by default) on the sale day, taxed 25% on its gain at the horizon. **Hold:** every lot is kept to the horizon and valued net then. |
| The concentration | The vested, unsold employer shares' gross value over: the shares, what the sales became in the index, the ESPP's cash not yet spent, and an **Other savings** field in shekels (0 by default, a button fills it from the Market plan's value) that grows with the index in each world. A reference line at 10%. |
| Into the Market plan | Per lot, a live link: a box in the Market tab's deposits card, "Add the Equity tab's sales as deposits". Each sold lot's net on its sale day, and the ESPP's refunds, become deposits in the Market plan's mix, computed again on every run from history and shown as read-only rows under the user's own. Withdraw gets them through the Market plan. |
| The lots unsold on the Market plan's end | Sold on that day (net, that year's tax) and deposited, so Withdraw gets all the money. |
| In Withdraw's worlds | The historical amounts: they move with the other deposits in Withdraw's realizations (M6); ES5's worlds stay on the Equity tab. |
| Future tax years | The CPI of each world: the brackets move by the world's own index (ES1's `index`), the CPI resampled with the stock in the bootstrap, drawn in the model. |
| Where | A fourth Plan tab, **Worlds**, under Equity (beside ESPP, RSU and Together), on both plans' lots; the Market tab gets the box. |
| Saving | The settings in `chartlab.equity`, the Market box in `chartlab.planner`, and **the last result too**, shown again after a reload. A **Run** button starts a background job (M8) with progress and Cancel; a result whose fields changed is marked stale. |
| What is shown | Bands (P10–P90, P25–P75, the median) of the net wealth a year for hold and diversify, bands of the concentration, a histogram of the end, and a statistics table (median, mean, P10, P90, the share of worlds diversify won); points at each year's end; nominal shekels, with a switch to **real** ones (deflated by each world's CPI). |
| The round | One session in two parts with their own commits: (1) the worlds, the concentration and diversify; (2) the link to the Market plan and Withdraw. |

### Answers (2026-12-05, before ES6)
| Question | Answer |
|---|---|
| The learn pages' depth | **In full, with a worked example:** the formulas, a table of symbols, one numbered example per page (the purchase or the vest, the tax, the net), how to read it, and the limits; about as long as `income-tax.md`. |
| Registered and linked | **Both:** `espp`, `rsu`, `section-102` and `income-tax` (written in ES1, not registered until now) join `CONCEPT_PAGES`, and each card of the Equity tab links its page ("Explained, with the formulas, in ..."). |
| The "Not verified" banner | **Kept until ES7:** every rule is still `verified=False`; the banner says the page is written in full and checked against the primary sources in ES7. |
| The RSU page and section 102 | **One source:** the RSU page explains the grant, the vesting, the grant value and the sale, and links the work/capital split to the page [Section 102](learn:section-102), which alone explains it in full. |
| The phase's review against the rules | **A review and its fixes:** every ES file (ES0–ES5) against `CLAUDE.md`, this plan and the ADRs (numbers through `format()`, `verified=False`, the safety rules, the tests, the guide); the findings and their fixes recorded in the ES6 ADR, every finding fixed. |
| The combined demo | **One path in `HANDOFF.md`:** the ES rounds' demo steps become one short end-to-end path under "דמו שממתין לסוף" (one employee from start to finish), replacing the separate steps; given to the user after the last round (DEF). |
| The guide and screenshots | **An overview and the Market link:** an opening paragraph to the guide's Equity section (what each view answers and when), links to the new learn pages, a screenshot of the Market tab's box with the Equity tab's deposits, and the Equity screenshots that changed taken again. |

### Answers (2026-12-05, ES6's review: what was built against what was asked)
| Question | Answer |
|---|---|
| The ESPP's work part against the 30-day mean before the offering start (answer 9's option) | **Dropped:** the purchase day's price stays the only base; ES7 brings it back if the law asks for it. |
| The RSU grant's default (answer 6 said shares) | **A value, as built:** \$10,000 a grant, turned into shares at its 30-day mean; shares stay the other choice. |
| The Worlds' values by default (ES5 said nominal) | **Real, as built:** today's shekels, nominal a switch. |
| The Equity tab's deposits in the Market plan (ES5 said rows under the user's own) | **Their own table, as built:** "Deposits from the Equity tab" under the results, each row with where it came from. |

### Answers (2026-12-04, ESPP on the chart, before ES3a)
| Question | Answer |
|---|---|
| The value at bar $t$ | A rolling window: $P_t = (1-d)\min(S_{t-L}, S_t)$, every bar a purchase day. |
| The bar $L$ months back | The same calendar date $L$ months earlier, or the last bar before it. |
| The sources | Only close (default), open, $(H+L)/2$ and $(O+C)/2$. |
| The intervals | Every interval, the window in calendar months. |
| The ranges | Wide: the discount 0–50 %, the lookback 1–60 months (defaults 15 % and 6). |
| The plot | A dashed line and the band between the price and it tinted. |
| Where | On the chart: the indicator and an ESPP compare panel in the sidebar; ES3 reuses the Python. |
| Picking $t_0$ | A click on the chart ("Pick on chart") and a DateField. |
| The ESPP tax after 24 months | As answer 9: the whole discount at the marginal rate, the rest at 25 %. |
| The 24 months' start | A selector: the purchase day $t_0$ (Israel, the default) or the offering start (the US). ES3 follows: answer 3 changed. |
| The marginal rate | A field on the panel (47 %), and the capital rate (25 %); "From my salary" after ES1. |
| A loss, the currency | A loss is offset at the capital rate; per share in the symbol's currency. |
| Shown after $t_0$ | Markers on the main chart, a gain pane below, a card at the crosshair. |
| The break-even | For the ESPP buyer, the regular buyer's as an option; defaults $p = 0$ %, net, the pane in %. |
| The annual % | A CAGR, shown from 30 days held. |
| The round | A new round ES3a before ES3. |

### Answers (2026-12-04, the RSU and many tickers, before ES3a and ES3b)
| Question | Answer |
|---|---|
| The RSU's grant value | The mean of 30 trading days before the grant; its own source (close, open, $(H+L)/2$, $(O+C)/2$), close by default. |
| Vesting | A selector: none (the default, a theoretical gain) or one lot after $V$ months (12). |
| The RSU's tax | 102 as ES_PLAN: up to the grant value at the marginal rate (capped by the value), the rest at 25 %; all marginal before 24 months from the grant. |
| One indicator or two | One indicator (`espp_price` with the RSU line as an option) and one panel, Equity compare. |
| The basis | Per share, with a "same amount" mode ($X$ = 10,000 in the symbol's currency). |
| The RSU in % | As a % of the grant value (100 % = $A$). |
| The RSU's break-even | A switch, in % of the grant value ($q$, default 100). |
| The grant day | The same $t_0$ as the purchase. |
| Where the review of many tickers goes | A Tickers tab in the panel. |
| Its tickers | A typed list, a watchlist and the employer's stocks (ES2). |
| Its time | Both: one day, and every purchase day of $N$ = 5 years sold after $H$ = 24 months (medians). |
| How many | Up to 50, in the background with progress. |
| The columns | The base, the net %, the annual % and the break-even (no extra statistics columns). |
| The rounds | ES3a grows to the RSU; a new ES3b for the Tickers tab. |

### Answers (2026-12-04, the sweep, before ES3c)
| Question | Answer |
|---|---|
| What can be swept | The purchase day $t_0$, the sale (its day or the holding $H$), the marginal rate $m$ and the vesting $V$. |
| The sale while $t_0$ moves | A selector, "the same holding $H$" by default, or one sale day. |
| Two parameters | Yes: one parameter gives a histogram, two give a heatmap. |
| The step | 5 trading days by default; the unit trading days, calendar days or months. |
| The metric | A selector; by default the ESPP's advantage over Regular, net, in percentage points. |
| Around the histogram | The metric against the swept value, the statistics, and a click that opens a case. |
| Overlapping cases | Not shown: the count only. |
| Where | A Sweep tab of the Equity compare panel, a new round ES3c. |
| Many tickers | Yes, ES3b's tickers with a ticker selector and a table of each ticker's statistics (narrowed on 2026-12-05 to the employer's two stocks, ES3b dropped). |
| The ranges of $m$ and $V$ | $m$ 31 %–50 % by 1; $V$ 0–48 months by 3; both editable. |
| The size | Up to 20,000 cases a ticker. |

### Answers (2026-12-05, after ES3a)
| Question | Answer |
|---|---|
| ES3b (the Tickers tab) | Dropped: different stocks are not a continuous axis like the purchase or sale day; the sweep on the employer's stock is what matters. |
| Its engine | The $t_0$ sweep moves to ES3c, which builds it. |
| Many tickers in ES3c | Only the employer's ESPP and RSU stocks, with a selector when they differ; no list or watchlist. |

### Answers (2026-12-05, before ES3c)
| Question | Answer |
|---|---|
| Splitting the round | No: the whole of ES3c in one session. |
| Where the results go | A panel under the chart, in the backtest results' row (B2); the fields stay in the panel's Sweep tab, and a case moves the chart. |
| Overlapping cases | The count and one line: neighbouring cases overlap, about $K$ periods that do not ($K$ = the purchase range over $H$). |
| The bars | Always daily (1D), whatever the chart's interval; a case opens on the chart's interval. |
| The first sweep | Every purchase day of the last 5 years, every 5 trading days, sold after $H$ = 24 months; the ESPP's net advantage. |
| The range of $H$ | 1 to 48 months, by 1. |
| Saving | With the chart's layout, in the Equity compare panel's object (the settings; the results are computed again). |
| Starting a run | A Run button: a background job with progress and Cancel; a result whose fields changed is marked stale. |

### Answers (2026-12-05, before ES2)
| Question | Answer |
|---|---|
| Where it is kept | Its own store in the browser (`chartlab.equity`), read by the chart, the watchlist and the Planner; to `app.db` with Phase DEF. |
| The salary fields | The gross monthly salary (taken as the taxable income), its yearly growth and the credit points (2.25). |
| The tax in the tab | Yes, one line through ES1's engine: the income tax, the surtax, National Insurance and health, the net and the marginal rate. |
| Setting the stocks | In the tab, and in a watchlist row's menu. |
| Both on one symbol | One badge, "ESPP·RSU". |
| Where the badge shows | The watchlist, the symbol card and the chart's legend. |
| The year | A selector, 2022 to four years ahead, this year by default; this year's salary grown to it. |
| The marginal rate | The tax on 1,000 ₪ more paid in one month, surtax and insurance included. |

### Answers (2026-12-05, before ES1)
| Question | Answer |
|---|---|
| Verified | Every year and rule `verified=False`, the official tables too: ES7 checks the copy. |
| The National Insurance pages | `www.btl.gov.il` allowed in the environment and read (rates, income limits, 2026). |
| The years | 2022–2026 from the tables, 2027 as 2026, then the CPI from 1 January 2027 without catching up; before 2022 the 2022 table. |
| Without a CPI path | An assumed 2% a year, a field (`index`). |
| The income | The year's taxable income; pension deposits' credits and deductions out of scope. |
| Credit points | A field, 2.25 by default. |
| The 2% on capital | Capital is the top slice of the year; capital alone above the threshold an option. (Changed on 2026-12-22: capital alone is the default, ADR 0106.) |
| National Insurance on a one-time amount | By the month it is paid; the year's twelve ceilings an option. |
| Exposure | Backend only. |
| The learn page | `income-tax.md` in full, marked "Not verified", not in `CONCEPT_PAGES`. |

### Answers (2026-12-05, before ES0)
| Question | Answer |
|---|---|
| The rules | 15: `split_work`, `split_capital`, `surtax`, `rsu_work`, `espp_work`, `holding_period`, `early_sale`, `tax_event`, `capital_loss`, `ni_health`, `track_3i`, `foreign_share`, `brackets_2026`, `credit_point`, `us_423`. |
| Rules already read officially (M4, M5) | Referenced by id in `see`, kept `verified=True` where they are; not restated as unverified. |
| The structure | A new `EquityRule`: id, rule, sources, `verified` required (no default), the user's `choice`, `see`, read. |
| The numbers | A few constants beside the rules (25 %, 47 %, 24 months, 30 days, the surtax's); the brackets, credit points and National Insurance tables by year are ES1's. |
| A holder of 10 % or more | Recorded (30 %), out of scope: the model keeps 25 % and says so. |
| An early sale | The whole gain over the price paid is work income at the marginal rate (confirmed); a loss is a capital loss. |
| The work-income part of a foreign share | In shekels at the sale day's exchange rate; the purchase or grant day's an option on the form. |
| The sources | Each rule cites only the links whose title is about it; the others cite the general guides; "searched, page not opened". |
| The learn pages | `espp`, `rsu`, `section-102` in `docs/indicators`, skeletons marked "Not verified", registered when written (ES3a or ES6). |
| Exposure | Backend only until ES2 and ES3a. |
