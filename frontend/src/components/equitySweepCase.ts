import type { EquityCompare } from '../api/equityCompare.ts';
import {
  SWEEP_METRICS,
  SWEEP_PARAMS,
  type EquitySweepResult,
  type SweepParam,
} from '../api/equitySweep.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { format } from './formatNumber.ts';

export const day = (seconds: number) => new Date(seconds * 1000).toISOString().slice(0, 10);

/** A case's value in its metric's terms ("ESPP" / "Regular" for the winner). */
export function sweepValue(
  v: number | null | undefined,
  metric: EquitySweepResult['metric'],
  currency: string | undefined,
): string {
  const kind = SWEEP_METRICS[metric].kind;
  if (kind === 'winner') return v == null ? '—' : v > 0 ? 'ESPP' : 'Regular';
  if (kind === 'money') {
    return format(v, 'money', { signed: true, ...(currency === undefined ? {} : { currency }) });
  }
  return format(v, 'fraction', { signed: true });
}

/** A swept parameter's value: a day, months, or a rate. */
export function paramValue(v: number | undefined, param: SweepParam): string {
  if (v === undefined) return '—';
  const kind = SWEEP_PARAMS[param].kind;
  if (kind === 'date') return day(v);
  return kind === 'rate' ? format(v, 'fraction') : `${format(v, 'count')} mo`;
}

/** Case `k` (x-major) as its axes' values. */
export function caseAxes(r: EquitySweepResult, k: number): { x: number; y: number | undefined } {
  const ny = Math.max(r.y.length, 1);
  return {
    x: r.x[Math.floor(k / ny)] ?? Number.NaN,
    y: r.y_param === null ? undefined : r.y[k % ny],
  };
}

/**
 * Case `k` in the Compare tab and on the chart: its purchase day, its sale bar (the "Sale" line,
 * the card read there), the swept rate or vesting; the chart scrolls to the sale (to the
 * purchase's symbol first when the sweep ran on the employer's other stock).
 */
export function showCase(r: EquitySweepResult, k: number): void {
  const t0 = r.t0[k];
  const sale = r.sale[k];
  if (t0 === undefined || sale === undefined) return;
  const changes: Partial<EquityCompare> = { time: t0, sale_time: sale };
  const { x, y } = caseAxes(r, k);
  for (const [param, v] of [
    [r.x_param, x],
    [r.y_param, y],
  ] as const) {
    if (param === 'marginal' && v !== undefined) changes.marginal_rate = v;
    if (param === 'vesting' && v !== undefined) {
      changes.vesting = true;
      changes.vesting_months = v;
    }
  }
  const chart = useChartStore.getState();
  if (chart.symbol !== r.symbol) chart.setSymbol(r.symbol);
  useChartStore.getState().setEquityCompare(changes);
  useEquitySweepStore.getState().setTab('compare');
  // The chart's own bar at or after the sale (a daily bar's time is its day).
  const bars = useChartDataStore.getState().data?.bars ?? [];
  const bar = bars.find((b) => barSeconds(b.time) >= sale);
  useChartDataStore.getState().focusBar(bar?.time ?? day(sale));
}
