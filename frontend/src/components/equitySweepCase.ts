import type { EquityCompare } from '../api/equityCompare.ts';
import {
  SWEEP_METRICS,
  SWEEP_PARAMS,
  type EquitySweepResult,
  type SweepParam,
} from '../api/equitySweep.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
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
 * the card read there), the swept rate or vesting; the chart, on the sweep's symbol and daily bars,
 * scrolls to the sale (older pages load until it is in).
 */
export function showCase(r: EquitySweepResult, k: number): void {
  const t0 = r.t0[k];
  const sale = r.sale[k];
  // A skipped case has no sale to show.
  if (t0 === undefined || sale === undefined || r.value[k] == null) return;
  const changes: Partial<EquityCompare> = { time: t0, sale_time: sale };
  const { x, y } = caseAxes(r, k);
  for (const [param, v] of [
    [r.x_param, x],
    [r.y_param, y],
  ] as const) {
    if (param === 'marginal' && v !== undefined) changes.marginal_rate = v;
    if (param === 'vesting' && v !== undefined) {
      changes.vesting = true;
      // The panel's bounds (the engine keeps to them; a stored result may not).
      changes.vesting_months = Math.min(48, Math.max(0, Math.round(v)));
    }
  }
  // On the sweep's symbol and daily bars (a case's sale is a daily bar). A replay locks the
  // interval, and leaving its symbol would end it: then the case is not shown.
  const chart = useChartStore.getState();
  const moves = chart.symbol !== r.symbol || chart.interval !== '1D';
  if (moves && useReplayStore.getState().mode !== 'off') return;
  chart.setSymbol(r.symbol);
  chart.setInterval('1D');
  chart.setEquityCompare(changes);
  useEquitySweepStore.getState().setTab('compare');
  useChartDataStore.getState().focusBar(day(sale));
}
