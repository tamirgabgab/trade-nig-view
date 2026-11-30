import { useEffect, useState, type RefObject } from 'react';

import { isIntraday, isSecondInterval, type Bar, type Interval } from '../api/bars.ts';
import { newYorkDate, onTicks } from '../api/live.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';

const UNIT_SECONDS: Record<string, number> = { m: 60, h: 3600 };

/**
 * Where a live trade at `tickTime` falls against the chart's last bar: `inside` it (the bar
 * moves), `after` it (a new bar has begun: `after` bar lengths later), or `out` (not this chart's).
 * Bars to the second are 15 minutes behind, and a week or a month is left to its daily refresh.
 */
export function placeTick(
  last: Bar['time'],
  interval: Interval,
  tickTime: number,
): { where: 'inside' | 'out' } | { where: 'after'; bars: number } {
  if (typeof last === 'string') {
    return { where: interval === '1D' && newYorkDate(tickTime) === last ? 'inside' : 'out' };
  }
  const step = Number.parseInt(interval, 10) * (UNIT_SECONDS[interval.slice(-1)] ?? Number.NaN);
  if (!isIntraday(interval) || isSecondInterval(interval) || tickTime < last) {
    return { where: 'out' };
  }
  const bars = Math.floor((tickTime - last) / step);
  return bars === 0 ? { where: 'inside' } : { where: 'after', bars };
}

export interface LiveBarOptions {
  symbol: string;
  interval: Interval;
  /** Extended-hours trades move the chart too (it shows those hours). */
  extended: boolean;
  /** Off in a replay and on bars that are not trade prices (Heikin Ashi). */
  enabled: boolean;
}

/**
 * Live trades of `symbol` on the chart (A3): one inside the last bar moves it, without a reload;
 * the first one past it asks for the newest bars once (`refresh`), since the backend builds the
 * new bar. Returns the last bar as drawn while it differs from `last`, for the legend.
 */
export function useLiveBar(
  engine: RefObject<ChartEngine | null>,
  last: Bar | undefined,
  { symbol, interval, extended, enabled }: LiveBarOptions,
  refresh: () => void,
): Bar | null {
  const [moved, setMoved] = useState<{ from: Bar; bar: Bar } | null>(null);
  useEffect(() => {
    if (!enabled || last === undefined) return;
    let asked = 0; // bars past the last one already asked for
    return onTicks((ticks) => {
      const tick = ticks.findLast((t) => t.symbol === symbol);
      if (tick === undefined || !(tick.regular || extended)) return;
      const at = placeTick(last.time, interval, tick.time);
      if (at.where === 'inside') {
        const bar = engine.current?.setLastPrice(tick.price);
        if (bar != null) setMoved({ from: last, bar });
      } else if (at.where === 'after' && at.bars !== asked) {
        asked = at.bars;
        refresh();
      }
    });
  }, [engine, last, symbol, interval, extended, enabled, refresh]);
  return moved !== null && moved.from === last ? moved.bar : null;
}
