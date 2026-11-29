# ADR 0046 — Position sizing, the full cost model and the Day profile's early closes (B3)

- Status: Accepted (2026-11-29)

## Context
B3 of `docs/PHASE4_PLAN.md`: costs (a commission a share, a % or a fill; slippage in bps or a fraction of the bar's
range; a borrow for shorts), position sizing (fixed units, money, % of equity, a fixed risk at the stop, volatility
targeting with the HAR forecast of V1), risk exits (the ATR stop and trailing stop came with B1; a VaR-based size cap
from R2), and two items left for B3: the metrics measured from `equity[0]` instead of the capital (a B1 bug), and
the Day profile's early closes from the exchange calendar. The user's answers before B3 (2026-11-29): the sizing
belongs to the strategy (saved with it), the costs to the backtest; a detailed cost model whose defaults keep today's
results (a 0.05 % commission, no slippage, no borrow); whole units for stocks and ETFs, fractions elsewhere; **no
leverage** (never more than the equity); volatility targeting by the HAR forecast; the VaR cap as an option, off by
default; fix the metrics now; early closes from the exchange calendar; extend the golden model to the new rules
(approved); fixed-risk sizing without a stop is refused when saved; cash not invested earns nothing.

## Decision
- **Sizing** (`Sizing` in the strategy, `kind`, `value`, `var_cap`; default all of the equity, as in B1), at each
  entry with the equity :math:`E` (the cash: flat when it enters) and the fill price :math:`p` after slippage:
  `equity` :math:`E\,v/100`; `money` :math:`v`; `units` :math:`v\,p`; `risk` :math:`E\,v/100 \cdot p / d` (the stop's
  distance :math:`d`); `volatility` :math:`E\,v/100 / \sigma` (the HAR forecast a year at the bar before:
  `app/backtest/sizing.py`, refitted every 20 bars on the pairs whose outcome is known, a week ahead); with `var_cap`
  also at most :math:`E\,k/100 / \mathrm{VaR}` (the side's historical one-bar 99 % VaR over the 250 returns before).
  A VaR of zero (no losing bar in the window) cannot bind. Never more than :math:`E`. Units round down for stocks
  and ETFs. The forecast and the VaR are computed once a frame (memoised: a research reruns it tens of times). A size that cannot be computed (no stop level yet,
  no forecast or VaR yet) or rounds to nothing opens nothing and is counted (`decisions.unsized`, shown in the tab).
- **Costs** (the backtest's settings, `Settings` in the engine): each fill moves against the order by the slippage
  (bps of the price, plus a % of the **previous** bar's high - low: known at the fill) and pays the commission (a %
  of its value, so much a unit, so much a fill); a short pays its borrow a year at each close it is held (:math:`b/B`
  of its value a bar). A sale's slippage never takes it below zero. The levels (stop, target, trailing) are set from
  the slipped fill price. The reversal and conflict decisions and the hindsight price a fill at its proportional
  costs (the commission and the slippage by the price); the fixed ones, the range slippage and the borrow need the
  trade.
- **A trade's return** is its net profit over its entry's traded value (the same as B1's with all of the equity);
  the R multiple divides it by the stop's distance over the fill price.
- **Buy-and-hold** pays the same costs, buys whole units where the strategy would, reports its slipped fills and
  its return over what it bought; when the capital buys no whole unit it stays cash.
- **Metrics from the capital:** the total return, CAGR, Sharpe (the first bar's return included) and the drawdown
  (the capital a peak too) start from the capital, so the first bar's fills and move count.
- **The Day profile's session end** on the NYSE calendar is each session's own close from `exchange_calendars`
  (13:00 on half days), unless the universe gives the symbol's own hours; elsewhere as before.
- **C2's cost sweep** still multiplies the commission (0, 1, 2 and 4 times), the other costs fixed: its break-even is
  in commission % a fill, as saved research expects.
- **Claude's guide** describes `sizing` (kept at the default unless the text speaks of position size).
- **In the tab:** a Position size editor under the trade cap (a fixed risk is offered only with a stop), the size in
  the rules' text, the commission and slippage beside the capital, the rest under "More costs"; every cost set is
  named in the run's note, the results panel and the ideas' note (and the research summary says when there are more
  than the commission). The results panel's drawdowns start from the capital, as the metrics'.
- **Tests:** the golden model extended to sizing, commission, slippage, borrow and whole units, against the engine on
  400 random cases (four mutations of the new rules caught); hand vectors of each size and cost; a property that a
  higher cost never raises the final equity (no levels, no learned decisions); a property that a fixed risk loses its
  % at the stop (or the stop's distance on all the equity when that size would exceed it); the HAR forecast and the
  VaR causal (a prefix gives the same values); an early close at 13:00; the metrics' hand vectors from the capital.

## Consequences
- + Every number is net of a realistic, chosen cost; the size of a trade is a rule of the strategy, like its exits.
- + The fixed-risk and volatility sizes make the trades comparable across symbols and years (B4, B7).
- − Results change: whole shares leave cash idle on stocks and ETFs, and the metrics now start from the capital
  (buy-and-hold pays its entry and the first bar's move).
- − The volatility size needs about 150 bars before its first forecast; the VaR cap 250: entries before open nothing.
- − No leverage, and idle cash earns nothing (the user's choices): a small size looks worse than with interest.
