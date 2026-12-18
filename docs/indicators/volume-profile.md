# Volume profile: where the volume traded by price

A **volume profile** turns the chart's volume sideways: instead of how much traded on each bar, it shows how much
traded at each price over a stretch of bars. The prices where most of the volume changed hands often act as
support or resistance later, because many traders hold positions there.

It is a research tool, not investment advice.

## Three ways to show it
- **Visible range** (Structure › *Volume profile: visible range*): one profile of the bars on the screen, drawn
  against the right edge, a quarter of the pane wide. It follows every scroll and zoom.
- **Fixed range** (the *Volume profile* tool among the measurement tools): two clicks pick the first and the last
  bar; the profile is drawn over that span and stays with the drawing.
- **Each session** (Structure › *Volume profile: each session (intraday)*): one profile per trading day on an
  intraday chart, each drawn over its own day. On a daily or longer interval it shows nothing.

## How it is built
The profile is made from **the chart's own bars**, so it follows the interval, ADJ, ETH and the replay cursor.
The price range of the window, from the lowest low $L$ to the highest high $H$, is cut into $n = 24$ equal rows of
height $h = (H - L)/n$. Without the trades inside a bar, a bar's volume $V$ is spread evenly over its own
high–low: a row $[a, b)$ gets

$$V \cdot \frac{\max(0, \min(b, \text{high}) - \max(a, \text{low}))}{\text{high} - \text{low}}$$

and a bar with high = low puts all its volume in the row of its price. A bar counts as **up** (green) when its
close is at or above its open, else **down** (red); each row shows the two parts side by side.

## The levels
- **POC (point of control):** the row with the most volume, drawn as a line. On a tie, the lowest such row.
- **Value area:** the rows around the POC that hold 70 % of the window's volume, drawn darker. It starts at the
  POC and adds, one row at a time, the neighbour above or below with more volume (above on a tie) until 70 % is
  reached. Its low and high edges are often read as the range where the market agreed on a price.

## Limits
- Spreading a bar's volume evenly over its range is an approximation: a 1-minute chart gives a much finer profile
  than a daily one over the same days. A symbol without volume (an index, some FX pairs) has no profile.
- Rows are equal in price, not in ticks, so on a narrow window a row may be smaller than the symbol's tick.
