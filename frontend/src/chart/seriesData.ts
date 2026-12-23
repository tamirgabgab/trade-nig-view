/**
 * Pure helpers that turn API bars into chart series data. No lightweight-charts import here, so
 * the math is unit-testable without a canvas.
 */
import type { Bar } from '../api/bars.ts';
import type { LineSource } from './chartTypes.ts';
import { toZoneSeconds } from './timeZone.ts';

/** 'YYYY-MM-DD' (daily and longer) or display-zone seconds (intraday, see `chartTimes`). */
export type ChartTime = string | number;

export interface CandlePoint {
  time: ChartTime;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface VolumePoint {
  time: ChartTime;
  value: number;
  color: string;
}

export interface LogicalRange {
  from: number;
  to: number;
}

/** Bars shown when a symbol is opened (about 7 months of daily bars). */
export const INITIAL_VISIBLE_BARS = 150;
/** Empty bar slots kept right of the last bar, as in TradingView. */
export const RIGHT_OFFSET_BARS = 5;

/** True when the bars are intraday (their times are UTC epoch seconds). */
export function hasIntradayTimes(bars: readonly Bar[]): boolean {
  return typeof bars[0]?.time === 'number';
}

/**
 * Chart time of each bar. Session dates pass through; intraday UTC seconds are shifted to
 * wall-clock seconds in `timeZone`, because the chart formats every timestamp as UTC.
 */
export function chartTimes(bars: readonly Bar[], timeZone: string): ChartTime[] {
  if (!hasIntradayTimes(bars)) return bars.map((bar) => bar.time);
  return toZoneSeconds(
    bars.map((bar) => Number(bar.time)),
    timeZone,
  );
}

export function toCandles(bars: readonly Bar[], times: readonly ChartTime[]): CandlePoint[] {
  return bars.map(({ open, high, low, close }, i) => ({
    time: times[i] ?? '',
    open,
    high,
    low,
    close,
  }));
}

/**
 * Volume histogram colored by bar direction: `up` when close >= open, else `down`
 * (TradingView's default volume coloring).
 */
export function toVolume(
  bars: readonly Bar[],
  times: readonly ChartTime[],
  up: string,
  down: string,
): VolumePoint[] {
  return bars.map((bar, i) => ({
    time: times[i] ?? '',
    value: bar.volume,
    color: bar.close >= bar.open ? up : down,
  }));
}

/**
 * Logical range for a freshly opened chart: the last `visible` bars plus `rightOffset` empty slots.
 * With fewer bars than `visible`, every bar is shown.
 */
export function initialRange(
  barCount: number,
  visible = INITIAL_VISIBLE_BARS,
  rightOffset = RIGHT_OFFSET_BARS,
): LogicalRange {
  const last = Math.max(barCount - 1, 0);
  return { from: Math.max(barCount - visible, 0), to: last + rightOffset };
}

/**
 * Bar index under the crosshair, or null when the pointer is outside the data (left of the first
 * bar, in the right offset, or off the chart). `logical` is the chart's fractional bar index.
 */
export function crosshairIndex(
  logical: number | undefined,
  hasTime: boolean,
  barCount: number,
): number | null {
  if (!hasTime || logical === undefined) return null;
  const index = Math.round(logical);
  return index >= 0 && index < barCount ? index : null;
}

/** Price format for `decimals` digits, e.g. 2 -> precision 2, minMove 0.01. */
export function priceFormat(decimals: number): { precision: number; minMove: number } {
  const precision = Math.min(Math.max(Math.trunc(decimals), 0), 8);
  return { precision, minMove: 10 ** -precision };
}

export interface ColoredCandlePoint extends CandlePoint {
  color: string;
  borderColor: string;
  wickColor: string;
}

export interface LinePoint {
  time: ChartTime;
  value: number;
}

export const HOLLOW = 'rgba(0, 0, 0, 0)';

/**
 * Hollow candles (TradingView's definition): the **colour** follows the close against the previous
 * close (`up` when close >= previous close; the first bar compares with its own open), and the
 * **body** is hollow when the bar closed above its open, filled otherwise.
 */
export function toHollowCandles(
  bars: readonly Bar[],
  times: readonly ChartTime[],
  up: string,
  down: string,
): ColoredCandlePoint[] {
  return bars.map(({ open, high, low, close }, i) => {
    const reference = i === 0 ? open : (bars[i - 1]?.close ?? open);
    const color = close >= reference ? up : down;
    return {
      time: times[i] ?? '',
      open,
      high,
      low,
      close,
      color: close > open ? HOLLOW : color,
      borderColor: color,
      wickColor: color,
    };
  });
}

/**
 * Candles from index `from` on drawn with `fade` applied to their colours (provisional bars):
 * a coloured candle (hollow) keeps its own colours, a plain one takes `up` or `down` by
 * direction first. Earlier candles are returned as they are.
 */
export function fadeFrom<T extends CandlePoint>(
  points: readonly T[],
  from: number,
  up: string,
  down: string,
  fade: (color: string) => string,
  /** A rising candle's body, when it is not `up` (Terminal mode's empty one, ER6). */
  upBody = up,
): (T | ColoredCandlePoint)[] {
  return points.map((point, i) => {
    if (i < from) return point;
    if ('borderColor' in point) {
      const colored = point as unknown as ColoredCandlePoint;
      return {
        ...colored,
        color: fade(colored.color),
        borderColor: fade(colored.borderColor),
        wickColor: fade(colored.wickColor),
      };
    }
    const rising = point.close >= point.open;
    const color = fade(rising ? up : down);
    return { ...point, color: rising ? fade(upBody) : color, borderColor: color, wickColor: color };
  });
}

/** Close prices for line and area charts. */
/**
 * Another symbol's closes on this chart's times (Compare): only the bars whose time the chart
 * has, so the compared line never adds bars to the time axis (and never runs past a replay).
 */
export function compareLine(
  chart: readonly ChartTime[],
  bars: readonly Bar[],
  timeZone: string,
  field: LineSource = 'close',
): LinePoint[] {
  const shown = new Set(chart);
  return toLine(bars, chartTimes(bars, timeZone), field).filter((p) => shown.has(p.time));
}

/** One field of each bar (the close by default) as a line. */
export function toLine(
  bars: readonly Bar[],
  times: readonly ChartTime[],
  field: LineSource = 'close',
): LinePoint[] {
  return bars.map((bar, i) => ({ time: times[i] ?? '', value: bar[field] }));
}

/** An indicator output aligned with the bars: null (warm-up) becomes a whitespace point. */
export function toValueLine(
  values: readonly (number | null)[],
  times: readonly ChartTime[],
): (LinePoint | { time: ChartTime })[] {
  return times.map((time, i) => {
    const value = values[i];
    return value === null || value === undefined ? { time } : { time, value };
  });
}

/** Bar colours of a histogram output by sign and direction (backend output `style` keys). */
export interface HistogramColors {
  /** Above zero and rising. */
  up: string;
  /** Above zero and falling. */
  upWeak: string;
  /** Below zero and falling. */
  down: string;
  /** Below zero and rising. */
  downWeak: string;
}

/**
 * Histogram bars (MACD style): the colour says whether the value is above or below zero and
 * whether it grew since the previous bar, as TradingView's `hist[1] < hist`: a missing or equal
 * previous bar counts as not growing.
 */
export function toHistogram(
  values: readonly (number | null)[],
  times: readonly ChartTime[],
  colors: HistogramColors,
): ({ time: ChartTime; value: number; color: string } | { time: ChartTime })[] {
  return times.map((time, i) => {
    const value = values[i];
    if (value === null || value === undefined) return { time };
    const previous = values[i - 1];
    const rising = previous !== null && previous !== undefined && value > previous;
    const color =
      value >= 0 ? (rising ? colors.up : colors.upWeak) : rising ? colors.downWeak : colors.down;
    return { time, value, color };
  });
}

/** Values and colours of one marker output (see `toMarkers`). */
export interface MarkerSource {
  values: readonly (number | null)[];
  color: string;
  upColor?: string | undefined;
  downColor?: string | undefined;
  /** A fixed look (pivots: a dot above or below the bar; strategy signals) instead of arrows by
   *  sign. */
  shape?: 'circle' | 'square' | 'arrowUp' | 'arrowDown' | undefined;
  position?: 'belowBar' | 'aboveBar' | undefined;
  /** Draw each marker this many bars to the left of its value's bar. */
  shift?: number | undefined;
  /** A fixed-look marker writes its value beside it (the news marks' headline counts, E9). */
  text?: boolean | undefined;
}

export interface MarkerPoint {
  time: ChartTime;
  /** `atPriceMiddle` with `price`: at a price (a fill's, LP2). */
  position: 'belowBar' | 'aboveBar' | 'atPriceMiddle';
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  color: string;
  text?: string;
  /** Reported by a click on it (`ChartEngine.onMarkerClick`, LP2). */
  id?: string;
  price?: number;
}

/**
 * Arrows for marker outputs (by bar index: +1 = up arrow below the bar, -1 = down arrow above it,
 * null or 0 = none), in time order as lightweight-charts requires. Colours default to `color`.
 * A source with a fixed `shape` and `position` marks every bar with a value (any number) that way,
 * `shift` bars to the left, with the value as its `text` if asked.
 */
export function toMarkers(
  lines: readonly MarkerSource[],
  times: readonly ChartTime[],
): MarkerPoint[] {
  const out: MarkerPoint[] = [];
  times.forEach((time, i) => {
    for (const line of lines) {
      const value = line.values[i + (line.shift ?? 0)];
      if (value === null || value === undefined) continue;
      if (line.shape !== undefined && line.position !== undefined) {
        const { position, shape, color } = line;
        out.push({ time, position, shape, color, ...(line.text ? { text: String(value) } : {}) });
        continue;
      }
      if (value === 0) continue;
      const up = value > 0;
      out.push({
        time,
        position: up ? 'belowBar' : 'aboveBar',
        shape: up ? 'arrowUp' : 'arrowDown',
        color: (up ? line.upColor : line.downColor) ?? line.color,
      });
    }
  });
  return out;
}

/**
 * How many bars were prepended when `next` replaced `previous` (older history loaded), or 0 if
 * `next` is not `previous` with older bars in front (a different data set or a refresh).
 */
export function prependedCount(previous: readonly Bar[], next: readonly Bar[]): number {
  const added = next.length - previous.length;
  if (added <= 0 || previous.length === 0) return 0;
  return next[added]?.time === previous[0]?.time && next.at(-1)?.time === previous.at(-1)?.time
    ? added
    : 0;
}

/**
 * An own pane's digits (UX4): a bounded oscillator (a level off zero: RSI 30/70, Stochastic 20/80)
 * shows 2; one in the price's units (no level, or only 0: MACD, ATR) its symbol's tick, at least 2.
 */
export function paneDecimals(levels: readonly number[], decimals: number): number {
  return levels.some((level) => level !== 0) ? 2 : Math.max(2, decimals);
}
