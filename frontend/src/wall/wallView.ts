import type { LedgerHolding } from '../api/ledger.ts';
import type { WallChart } from '../api/wall.ts';

/** The wall's drawing (WV4), pure: prices in a box of `BOX` × `BOX`, stretched to the card. */
export const BOX = 100;
/** Kept free over the highest price and under the lowest, so a line is not cut at the edge. */
const MARGIN = 4;
/** A candle's body, as a share of its place. */
const BODY = 0.7;
/** The least height of a body: an open and close at one price is still seen. */
const DOJI = 0.8;

/** The prices a card shows, from its bottom to its top. */
export interface Span {
  low: number;
  high: number;
}

/** The change since `base` at `price`, a fraction. */
const changeOf = (price: number, base: number) => price / base - 1;

/** The lowest and highest change over every chart, for one scale; null: none has a percent. A
 *  price that is not above zero (a spread's) has none, and would flatten all the others. */
export function commonScale(charts: readonly WallChart[]): Span | null {
  let out: Span | null = null;
  for (const { base, low, high } of charts) {
    if (base == null || low == null || high == null || low <= 0) continue;
    const [l, h] = [changeOf(low, base), changeOf(high, base)];
    out =
      out === null
        ? { low: l, high: h }
        : { low: Math.min(out.low, l), high: Math.max(out.high, h) };
  }
  return out;
}

/** A card's prices: its own, or those the common `scale` gives it; null: nothing to draw (no
 *  prices, or on a common scale a price that has no percent). */
export function spanOf({ base, low, high }: WallChart, scale: Span | null): Span | null {
  if (base == null || low == null || high == null) return null;
  if (scale === null) return { low, high };
  return low > 0 ? { low: base * (1 + scale.low), high: base * (1 + scale.high) } : null;
}

/** A price's distance from the top, outside the box beyond the span; a flat history is in the
 *  middle, and every other price is beyond it. */
export function yOf(price: number, { low, high }: Span): number {
  if (high <= low) return price === low ? BOX / 2 : price > low ? -Infinity : Infinity;
  return MARGIN + ((high - price) / (high - low)) * (BOX - 2 * MARGIN);
}

// eslint-disable-next-line no-restricted-syntax -- SVG geometry, not a displayed number
const at = (v: number) => v.toFixed(2);

/** A line through the closes, the first at the left edge and the last at the right one; a single
 *  close is level across. */
export function linePath(closes: readonly number[], span: Span): string {
  if (closes.length === 1) return linePath([...closes, ...closes], span);
  const step = BOX / (closes.length - 1);
  return closes.map((c, i) => `${i === 0 ? 'M' : 'L'}${at(i * step)} ${at(yOf(c, span))}`).join('');
}

/** The rising and the falling candles, two paths each (not a shape per bar): wicks and bodies. */
export function candlePaths(candles: WallChart['candles'], span: Span) {
  const paths = { up: { wicks: '', bodies: '' }, down: { wicks: '', bodies: '' } };
  const place = BOX / candles.length;
  candles.forEach(([open, high, low, close], i) => {
    const to = paths[close >= open ? 'up' : 'down'];
    const centre = (i + 0.5) * place;
    const [left, right] = [centre - (BODY * place) / 2, centre + (BODY * place) / 2];
    const middle = (yOf(open, span) + yOf(close, span)) / 2;
    const half = Math.max(Math.abs(yOf(open, span) - yOf(close, span)), DOJI) / 2;
    to.wicks += `M${at(centre)} ${at(yOf(high, span))}V${at(yOf(low, span))}`;
    to.bodies += `M${at(left)} ${at(middle - half)}H${at(right)}V${at(middle + half)}H${at(left)}Z`;
  });
  return paths;
}

/**
 * The average cost of a unit of each symbol the real accounts hold, over all of them, in the
 * currency its bars are in (`currencyOf`). None where the cost is in another currency and has no
 * shekel value; a Model portfolio is not held.
 */
export function averageCosts(
  holdings: readonly LedgerHolding[],
  currencyOf: (symbol: string) => string | undefined,
): Map<string, number> {
  const sums = new Map<string, { cost: number; units: number }>();
  for (const h of holdings) {
    if (h.model || !h.has_bars) continue;
    const currency = currencyOf(h.chart_symbol);
    const cost = h.currency === currency ? h.cost : currency === 'ILS' ? h.cost_ils : null;
    const sum = sums.get(h.chart_symbol) ?? { cost: 0, units: 0 };
    sums.set(h.chart_symbol, { cost: sum.cost + (cost ?? NaN), units: sum.units + h.units });
  }
  return new Map(
    [...sums].flatMap(([symbol, { cost, units }]) =>
      Number.isFinite(cost) && units > 0 ? [[symbol, cost / units] as const] : [],
    ),
  );
}
