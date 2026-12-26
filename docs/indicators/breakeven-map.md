# The breakeven map

The breakeven map asks the comparison again at many pairs of constant rates: the apartments' yearly appreciation
across, the market's yearly return up. Each cell is shaded by how much A leads B there, and a line marks where the
two end equal.

## What it answers

*"The answer depends on two numbers nobody knows: how fast apartments will rise, and how much the market will return.
For which pairs does buying win? How far is the plan as I typed it from the line where the answer flips?"*

The map is drawn on request, in the background, because each of its 221 cells is a run of the whole plan.

## Formula

### A cell

$$
\Delta(g, g_m) = W_A(g, g_m) - W_B(g, g_m), \qquad
g \in \{-2\%, -1\%, \dots, 10\%\}, \quad g_m \in \{-2\%, -1\%, \dots, 14\%\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g$ | every apartment's yearly appreciation, constant over the plan | −2 % to 10 % |
| $g_m$ | the market's yearly return: every account holds one asset growing at it, C's and D's too | −2 % to 14 % |
| $W_A, W_B$ | the pair's end values at those rates, everything else as typed (rent, rates, taxes, costs) | ₪ |
| $\Delta(g, g_m)$ | the cell: A minus B, nominal or in today's shekels; with an objective other than the end value, A's score minus B's | ₪ or the objective's units |

A cell where the plan cannot run (a sale that cannot repay its loan) is left empty.

### The line

On each row $g_m$, the appreciation at which the pair ends equal, searched like the other breakevens
([what the answer depends on](learn:what-the-answer-depends-on)):

$$
g^*(g_m):\ \Delta(g^*, g_m) = 0, \qquad g^* \in [-20\%,\ 50\%]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g^*(g_m)$ | the breakeven appreciation on the row of $g_m$; none when one of the two leads over the whole range | % a year |

Right of the line A is ahead, left of it B (when A holds the apartment). A row with no breakeven in the range has no
point of the line, and the line breaks there. A row with several (possible with an objective that is not the end value)
shows each as a dot, and the line breaks there too.

### Today's point

The plan as typed, on the same axes: the yearly growth of the pair's first apartment's value from its purchase to its
sale, and the yearly return over that span of the mix that holds the pair's money (dividends in, before fees and
tax). A point off the map is drawn on its edge.

### The shades

$$
\text{shade}(\Delta) = \Big\lceil 4\,\frac{\lvert \Delta \rvert}{\max \lvert \Delta \rvert} \Big\rceil
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\max \lvert \Delta \rvert$ | the largest difference on the map, either way | ₪ |
| $\text{shade}$ | four steps toward A's colour or B's; 0 is grey, an exact tie | 0 to 4 |

## Worked example

An apartment bought for ₪1,000,000 in cash on 15 March 2010 and sold ten years later with selling costs of 2 %, no
rent, costs or tax, against the same money in the market. A ends with $V_0 (1 + g)^{10} (1 - \text{sell})$ and B with
$V_0 (1 + g_m)^{3{,}653/365.25}$ (the market grows by the 3,653 calendar days, the apartment by 120 months).

At $g = 4\%$ and $g_m = 5\%$:

$$
\Delta = 1{,}000{,}000 \times \big( 1.04^{10} \times 0.98 - 1.05^{3{,}653/365.25} \big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $1{,}000{,}000$ | the price, paid in cash on the first day | ₪ |
| $0.98$ | what is left after the 2 % selling costs | share |

which is **−₪178,364**: B ahead. On the row of 5 %, the two are equal at
$g^* = (1.05^{3{,}653/365.25} / 0.98)^{1/10} - 1 =$ **5.21 %**: the apartment must rise 0.21 points a year faster
than the market only to pay the selling costs back.

## How to read it

- **Grey is a tie, colour is a lead.** The legend's ends give the largest lead each way; four steps of each colour
  split it.
- **The line's slope says what matters.** A steep line means the market's return hardly moves the breakeven
  appreciation (the apartment's own costs and rent decide); a line along the diagonal means the two rates trade one
  for one.
- **Today's point against the line.** Its distance from the line, along the row, is how much the appreciation could
  be wrong before the answer flips.
- **Hover** a cell to read its rates and the difference; **Values** switches nominal and real for the end value.

## Where it comes from

- A two-way sensitivity table (a data table in spreadsheet terms) of the comparison, drawn as a heat map with its
  zero contour.
- The bisection and its bounds are the breakevens' ([what the answer depends on](learn:what-the-answer-depends-on)).

## Limits

- **Constant rates are not a history.** Every month grows at the same rate: no crash, no order of returns, no
  correlation between the two. Run history and Simulate show those.
- **One asset for every account.** The mix's spread, its dividends and its currency are replaced by one rate.
- **The rest stays as typed.** The rent, the mortgage's rates and the inflation do not move with the market or the
  apartments, though in life they often do.
- **A coarse grid.** Cells are a point apart; the line is searched exactly on each row but drawn straight between
  rows.
