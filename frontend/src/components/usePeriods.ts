import { useEffect, useMemo, useRef } from 'react';

import type { Bar, BarHistory } from '../api/bars.ts';
import { periodSpan, periodValues, type Period, type PeriodSpan } from '../chart/barsByTime.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import type { LineSource } from '../chart/chartTypes.ts';
import { useChartSetting } from '../store/workspaceStore.ts';
import { formatDay } from './calendar.ts';
import { localDate } from './formatClock.ts';

/** Older pages are not loaded past this many bars: a year of minutes, five of 5-minute bars. */
const MOST_BARS = 100_000;

/** "2025" for a whole year, else its first and last day. */
export function periodName({ start, end, over }: Period, zone: string): string {
  const [from, to] = [localDate(start, zone), end ?? localDate(over, zone)];
  const year = from.slice(0, 4);
  if (from === `${year}-01-01` && to === `${year}-12-31`) return year;
  return `${formatDay(from)} – ${formatDay(to)}`;
}

/** An earlier period over the chart, or why there is no line. */
export interface ShownPeriod {
  period: Period;
  span: PeriodSpan | null;
  note: string | null;
}

const NOTES = {
  after: 'no bar here yet to draw it from',
  none: 'no bars in it',
};

/**
 * The chart's earlier periods (WV2, ADR 0260), drawn on `engine` from its own bars: `bars`, cut at
 * a replay's bar. One older than the loaded bars loads older pages until it is in; `history` is
 * null while the bars shown are not yet the chart's own.
 */
export function usePeriods(
  engine: ChartEngine | null,
  slot: number,
  bars: readonly Bar[],
  field: LineSource,
  length: number,
  zone: string,
  history: BarHistory | null,
  theme: string,
): ShownPeriod[] {
  const periods = useChartSetting(slot, 'periods');
  const hasOlder = history?.hasOlder ?? false;
  const loading = history?.isLoadingOlder ?? true;
  const drawn = useMemo(
    () =>
      periods.map((period) => {
        const span = periodSpan(bars, period, length, zone, hasOlder);
        if (typeof span === 'string') return { period, span, values: [] };
        return { period, span, values: periodValues(bars, span, field) };
      }),
    [periods, bars, field, length, zone, hasOlder],
  );
  useEffect(() => {
    engine?.setPeriods(
      drawn.map(({ span, values }) => ({ values, over: typeof span === 'string' ? 0 : span.over })),
    );
    // The colours are the theme's when they are set.
  }, [engine, drawn, theme]);

  // Each older page is asked for once: a failed one is not asked for again and again.
  const asked = useRef<Bar | undefined>(undefined);
  const before = drawn.some(({ span }) => span === 'before');
  const first = history?.bars[0];
  useEffect(() => {
    if (!before || loading || !hasOlder || asked.current === first) return;
    if ((history?.bars.length ?? 0) >= MOST_BARS) return;
    asked.current = first;
    history?.loadOlder();
  }, [before, loading, hasOlder, first, history]);

  return useMemo(
    () =>
      drawn.map(({ period, span, values }) => ({
        period,
        span: typeof span === 'string' || values.length === 0 ? null : span,
        note:
          typeof span !== 'string'
            ? values.length === 0
              ? 'a price at or below zero'
              : null
            : span === 'before'
              ? loading
                ? 'loading older bars…'
                : 'no bars that far back'
              : NOTES[span],
      })),
    [drawn, loading],
  );
}
