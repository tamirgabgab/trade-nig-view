import { isIntraday } from '../api/bars.ts';
import type { TradeSpan } from '../api/earnings.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSameTimeStore } from '../store/sameTimeStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { flatByOf } from './exitRulesView.ts';
import { useDrawnPlan } from './useDrawnPlan.ts';

/**
 * The drawn trade's span for the earnings check (DT8, ADR 0128): its entry bar, the box's width
 * in bars and, with Same time of day on intraday bars, its flat-by ('close' or 'HH:MM').
 */
export function useTradeSpan(): TradeSpan | null {
  const interval = useChartStore((s) => s.interval);
  const sameTime = useSameTimeStore((s) => s.on);
  const clock = useSettingsStore((s) => s.sessionClock);
  const { entry, h } = useDrawnPlan();
  if (entry === undefined || h < 1) return null;
  return {
    interval,
    entry_time: barSeconds(entry.time),
    bars: h,
    flat_by: sameTime && isIntraday(interval) ? (flatByOf(clock) ?? 'close') : null,
  };
}
