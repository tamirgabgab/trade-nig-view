# Day trading: the path, page by page

ChartLab's day-trading tools follow one trade from a symbol on a scan to a decision in the journal. Each step is a
tool of its own with its own page; the [day-trade desk](learn:day-trade-desk) walks them in this order on one
screen. Every step is paper only: ChartLab sends no order anywhere and is not investment advice.

## The path

| Step | The question | Learn page | On the screen |
|---|---|---|---|
| 1. Scan | Which symbols broke their opening range today? | [The ORB scan](learn:orb-scan), [Opening range](learn:opening-range) | [Scan](learn:guide-chart#scan) |
| 2. News | What is new on it, and is a report inside the trade? | [News before the trade](learn:news-before-the-trade) | [News](learn:guide-indicators-and-analysis#news) |
| 3. Trigger | Did a closed bar break the range, and how old is it? | [The ORB scan](learn:orb-scan) | [The desk](learn:guide-desk) |
| 4. Exits | Where are the stop and the target, on the tick, and are they wide enough for the spread? | [Trade plan: exit rules](learn:trade-plan#exit-rules) | [Trade plan](learn:guide-indicators-and-analysis#trade-plan) |
| 5. History and the clock | Did this setup pay after costs, and what do paths from this time of day do by flat-by? | [Setup history](learn:setup-history), [Same time of day](learn:trade-plan#same-time-of-day-and-flat-by) | [Setup history](learn:guide-indicators-and-analysis#setup-history) |
| 6. Odds | One calibrated probability, and does it beat the base rate? A range with a stated coverage | [Odds](learn:odds) | [Odds](learn:guide-indicators-and-analysis#odds) |
| 7. Size | How many units does the smallest limit allow, and how strong is the evidence? | [Sizing and the check](learn:trade-sizing) | [Size and check](learn:guide-indicators-and-analysis#size-and-check) |
| 8. Check | PASS or BLOCK, each reason with its fix | [Sizing and the check](learn:trade-sizing#the-pre-trade-check) | [Size and check](learn:guide-indicators-and-analysis#size-and-check) |
| 9. Why | Which term moved the probability, which limit decided, and what would change it? | [Why](learn:odds-why) | [Odds](learn:guide-indicators-and-analysis#odds) |
| 10. Alerts | The stop, the target and flat-by as alerts in one go | [Alerts of the plan and the clock](learn:plan-alerts) | [Alerts](learn:guide-chart#alerts) |
| 11. Journal | How sure were you, and how often were you right? | [The decision journal](learn:decision-journal) | [Journal](learn:guide-indicators-and-analysis#journal) |

The daily setups (a 20-day closing high, a bull flag, a reclaim of the 20-day mean, RSI under 30, an oversold
bounce) are built-in strategies: [20-day closing high](learn:daily-close-high), [Bull flag](learn:daily-bull-flag),
[Reclaim of the 20-day mean](learn:daily-reclaim-mean), [RSI under 30](learn:daily-rsi-oversold),
[Oversold bounce](learn:daily-oversold-bounce). The same tools answer from Claude through the
[Claude skills](learn:guide-skills).

## One rule for the evidence

Each step asks for more evidence than the one before it, and a bigger position follows only from stronger
evidence, by rules set before the trade:

- **The verdict** ([Setup history](learn:setup-history)) compares the hit rate's interval with the **net**
  break-even, $p^* = |\bar L| / (\bar W + |\bar L|)$, and widens the interval by Šidák for every configuration tried
  on the symbol: $1 - \alpha_m = (1 - \alpha)^{1/m}$.
- **The size** ([Sizing and the check](learn:trade-sizing)) takes Kelly at the interval's **low end**, not at the
  estimate: $f = \varphi \max(0, \underline p - (1 - \underline p)/b)$, and caps the risk by the evidence ladder
  (thin, moderate, strong).
- **The probability** ([Odds](learn:odds)) is scored out of sample against the constant base rate: a model that
  does not beat it is shown as the base rate, not an edge.
- **Your own confidence** ([The decision journal](learn:decision-journal)) is scored the same way, on the decisions
  you recorded.

## What every step shares

- **Survivorship.** The universe holds today's listed symbols only; delisted and bankrupt stocks are missing, so
  every history on it looks better than the market was. There is no fix without a source of delisted symbols.
- **Costs are a model:** the backtest's commission and slippage, and the median spread by time of day once the
  symbol's table is ready; the screen says when the spread is not charged.
- **Each price shows its age.** Alpaca's free SIP data is 15 minutes late; a price older than the limit is not
  sized on.
- **In-sample is said.** Levels read from the same firings they are judged on (MAE and MFE) are marked in-sample.
- **A stop is a plan, not a guarantee:** a gap fills past it.
- **A matched rule is not a buy,** and a replay is not a prediction.
