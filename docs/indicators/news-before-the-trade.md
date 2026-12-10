# News before the trade

DT8 adds to [the News tab](learn:news) what a day trader reads before a trade: what each headline is about, which
headlines are new since you last looked, how far the price moved on the headline's day, and whether a report falls
inside the trade you drew. A headline is information, not a recommendation; nothing here places an order, and
ChartLab trades on paper only.

## Tags

Each headline gets tags by keyword: a tag says what the headline names, never whether it is good or bad. There is no
sentiment score and no direction. A headline has a tag when one of the tag's words or phrases appears in it as a
whole word, in any letter case: "deal" is not in "dealer", "Fed" is not in "Federer", "SEC" is not in "Second". A
space in a phrase also matches a hyphen ("class action", "class-action"). A headline may have several tags, or none.

These are the rules, exactly as the code has them:

| Tag | Words and phrases |
|---|---|
| `earnings` | earnings, eps, revenue, revenues, sales, guidance, outlook, quarterly, results, q1, q2, q3, q4, fiscal, profit, beats, misses |
| `analyst` | analyst, analysts, upgrade, upgrades, upgraded, downgrade, downgrades, downgraded, price target, maintains, reiterates, initiates, overweight, underweight, outperform, underperform, equal-weight, rating |
| `legal` | lawsuit, lawsuits, sue, sues, sued, litigation, court, settlement, class action, judge, jury, verdict, patent, fraud, subpoena |
| `deal` | acquire, acquires, acquired, acquisition, merger, merge, merges, buyout, takeover, deal, deals, partnership, partners, agreement, contract, joint venture, stake |
| `capital` | buyback, buy back, repurchase, dividend, dividends, offering, ipo, stock split, debt, notes, bond, bonds, financing, convertible, capital raise |
| `people` | ceo, cfo, coo, cto, chairman, chairwoman, president, executive, executives, resigns, resigned, resignation, appoints, appointed, names, steps down, board, director, founder, insider |
| `risk` | recall, recalls, warns, warning, cyberattack, breach, hack, outage, bankruptcy, default, layoffs, job cuts, shortage, delay, delays, delayed, short seller |
| `halt` | halt, halts, halted, trading halt, suspended, suspension, luld, circuit breaker, resumes trading |
| `regulatory` | fda, sec, ftc, doj, regulator, regulators, regulatory, approval, approves, approved, antitrust, probe, ban, banned, sanctions, license, clearance |
| `macro` | fed, federal reserve, fomc, interest rate, interest rates, rate cut, rate hike, inflation, cpi, ppi, jobs report, payrolls, gdp, recession, treasury yields, tariff, tariffs, unemployment, economy |

A keyword rule is blunt: "Insider sales" is tagged both `earnings` (sales) and `people` (insider). Read the headline,
not the tag. **Settings › Day trading › News** chooses which tags are shown; hiding one changes only what you see,
never a count, [the News indicator](learn:news) or the event study.

## New since you looked

ChartLab keeps, for each symbol, the time of the newest headline the News tab showed you. It lives in ChartLab's
own database (`app.db`), so it survives a restart and a cleared browser. When the tab next opens on that symbol,
every headline written after that time, within the last few days (7, a setting), is marked **New**; the marks stay
until the tab opens on it again. **Mark all seen** clears them at once. A replay never moves it: looking at the past
is not reading today's news. A headline Alpaca publishes later than its own time can arrive with an older time and
not be marked.

## The move beside a headline

A headline belongs to a trading day: the session it came out in, or the next one when it came out after the close,
over a weekend or on a holiday (as the News tab's bars count it). Beside it is that day's move from yesterday's
close, unadjusted, the same definition as [the % move alert](learn:plan-alerts):

$$
m_d = 100 \left( \frac{P_d}{C_{d-1}} - 1 \right)\,\%
$$

where $C_{d-1}$ is the last daily close dated before day $d$ (Friday's for a Monday, the day before a holiday's for
the day after), and $P_d$ is

- the day's own close once it closed (a half day's 13:00 close too);
- the fresh price while it is open, with its age (IEX's live minute, else the newest bar), regular hours only;
- nothing before the open ("not open yet"), and nothing when no price traded in today's session yet.

**MOVING** marks a day whose move is at least 3 % either way (a setting). In a replay the move stops at the cursor.

## Earnings inside the trade

A report can move the price far past a stop overnight. You enter the date of a symbol's next report in the News tab
(ChartLab has no source for it: Alpaca's corporate actions list splits, dividends and mergers, not earnings), and
when in the day: before the open, after the close, or unknown.

The trade runs from the Trade plan's entry $t_0$ to its end $t_1$: the end of the drawing's last bar (the box's
width, on the exchange's sessions, early closes included), or with **Same time of day** the earlier of that and
flat-by. With the report's session opening at $O$ and closing at $C$:

- **before the open:** inside when $t_0 < O \le t_1$ (an entry at the open buys after the report);
- **after the close:** inside when $t_0 \le C < t_1$ (an exit at the close sells before it);
- **time unknown:** inside when the trade touches the report's date at all, the careful reading.

The Plan tab shows the result, and **Size & check** lists it as a warning: it never turns PASS into BLOCK. With no
date, or a date before the trade (the report after it is not known), it says **unknown**, never a silent pass. An
ETF, a coin, a future or an index has no earnings.

## Limits

- **Tags are keywords, not meaning.** "earnings" is tagged on a headline about anyone's earnings, and a headline that
  says nothing tagged gets no tag. No sentiment is guessed: a tag says what the headline is about, never whether it
  is good or bad.
- **Only Alpaca's headlines.** No SEC filings (8-K) and no other source; a story Alpaca does not carry is not here.
- **The earnings date is yours.** ChartLab keeps the date you type; a moved report is a wrong date until you change
  it, and the warning trusts it.
- **The move is not the headline's effect.** It is the day's change from the previous close, whatever moved it.
- Not investment advice.

Where it is on the screen: the guide's [News](learn:guide-indicators-and-analysis#news); the whole path of a day
trade: [Day trading](learn:day-trading).
