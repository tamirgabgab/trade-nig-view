import { EQUITY_RANGES, EQUITY_SETTINGS_DEFAULTS } from '../store/equitySettings.ts';
import { isRecord, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/**
 * The Equity compare panel's Sweep tab (ES3c): one or two of t0, the holding or the sale day,
 * the marginal rate and the vesting stepped over a range, every case on the daily bars, in the
 * background. Stored with the panel in the layout (`equity_compare.sweep`).
 */
export type SweepParam = Schemas['SweepAxisSettings']['param'];
export type SweepUnit = Schemas['SweepAxisSettings']['unit'];
export type SweepMetric = Schemas['EquitySweepSettings']['metric'];
export interface SweepAxis {
  param: SweepParam;
  /** Null: the parameter's default (a date axis: 5 years back of the last bar, to it). */
  start: number | null;
  stop: number | null;
  step: number;
  unit: SweepUnit;
}
export interface EquitySweep {
  /** A date axis's default range: this many months back of the last bar, to it (DEF9). */
  months_back: number;
  x: SweepAxis;
  y: SweepAxis | null;
  holding_months: number;
  /** One sale day for every case (UTC seconds); null: each case held `holding_months`. */
  sale: number | null;
  metric: SweepMetric;
  /** The employer's other stock (ES2) instead of the chart's; null: the chart's. */
  symbol: string | null;
}
export type EquitySweepResult = Schemas['EquitySweepResponse'];

/** The app's Sweep (Settings › Equity's defaults, the one copy). */
const SWEEP = EQUITY_SETTINGS_DEFAULTS.sweep;

/** Each parameter: its label, how its values read, and its axis when picked. */
export const SWEEP_PARAMS: Record<
  SweepParam,
  { label: string; kind: 'date' | 'months' | 'rate'; axis: SweepAxis }
> = {
  t0: {
    label: 'Purchase day',
    kind: 'date',
    axis: { param: 't0', start: null, stop: null, step: SWEEP.step, unit: 'trading' },
  },
  holding: {
    label: 'Holding (months)',
    kind: 'months',
    axis: { param: 'holding', start: 1, stop: 48, step: 1, unit: 'trading' },
  },
  sale: {
    label: 'Sale day',
    kind: 'date',
    axis: { param: 'sale', start: null, stop: null, step: SWEEP.step, unit: 'trading' },
  },
  marginal: {
    label: 'Marginal tax',
    kind: 'rate',
    axis: { param: 'marginal', start: 0.31, stop: 0.5, step: 0.01, unit: 'trading' },
  },
  vesting: {
    label: 'Vesting (months)',
    kind: 'months',
    axis: { param: 'vesting', start: 0, stop: 48, step: 3, unit: 'trading' },
  },
};

/** Each metric: its label and how a case's value reads ('winner': 1 the ESPP, 0 the regular). */
export const SWEEP_METRICS: Record<
  SweepMetric,
  { label: string; kind: 'fraction' | 'money' | 'winner' }
> = {
  espp_vs_regular: { label: 'ESPP − regular, net %', kind: 'fraction' },
  rsu_vs_regular: { label: 'RSU − regular, net on the amount', kind: 'money' },
  net_regular: { label: 'Net % (regular)', kind: 'fraction' },
  net_espp: { label: 'Net % (ESPP)', kind: 'fraction' },
  net_rsu: { label: 'Net % of the grant (RSU)', kind: 'fraction' },
  annual_regular: { label: 'Annual net % (regular)', kind: 'fraction' },
  annual_espp: { label: 'Annual net % (ESPP)', kind: 'fraction' },
  money_regular: { label: 'Net gain (regular)', kind: 'money' },
  money_espp: { label: 'Net gain (ESPP)', kind: 'money' },
  money_rsu: { label: 'Net (RSU)', kind: 'money' },
  winner: { label: 'Who comes out ahead', kind: 'winner' },
};
/** The metrics the RSU's vesting moves. */
export const RSU_METRICS: readonly SweepMetric[] = ['rsu_vs_regular', 'net_rsu', 'money_rsu'];

export const SWEEP_DEFAULTS: EquitySweep = {
  months_back: SWEEP.months_back,
  x: SWEEP_PARAMS.t0.axis,
  y: null,
  holding_months: SWEEP.holding_months,
  sale: null,
  metric: SWEEP.metric,
  symbol: null,
};
const [BACK_MIN, BACK_MAX] = EQUITY_RANGES['sweep.months_back'] ?? [0, 0];

const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : null);

function sanitizeAxis(value: unknown): SweepAxis | null {
  if (!isRecord(value) || typeof value['param'] !== 'string' || !(value['param'] in SWEEP_PARAMS)) {
    return null;
  }
  const own = SWEEP_PARAMS[value['param'] as SweepParam].axis;
  const step = num(value['step']);
  const unit = value['unit'];
  return {
    param: own.param,
    start: num(value['start']),
    stop: num(value['stop']),
    step: step !== null && step > 0 && step <= 10_000 ? step : own.step,
    unit: unit === 'trading' || unit === 'calendar' || unit === 'months' ? unit : own.unit,
  };
}

/** A stored Sweep tab: a field of the wrong kind reads as its default. */
export function sanitizeSweep(value: unknown): EquitySweep {
  if (!isRecord(value)) return SWEEP_DEFAULTS;
  const holding = num(value['holding_months']);
  const back = num(value['months_back']);
  const sale = num(value['sale']);
  const symbol = value['symbol'];
  return {
    // A panel stored before DEF9: the app's 60 months, not Settings' (its numbers stay).
    months_back:
      back !== null && Number.isInteger(back) && back >= BACK_MIN && back <= BACK_MAX
        ? back
        : SWEEP_DEFAULTS.months_back,
    x: sanitizeAxis(value['x']) ?? SWEEP_DEFAULTS.x,
    y: sanitizeAxis(value['y']),
    holding_months:
      holding !== null && holding >= 1 && holding <= 120
        ? Math.round(holding)
        : SWEEP_DEFAULTS.holding_months,
    sale: sale !== null && sale >= 0 ? sale : null,
    metric:
      typeof value['metric'] === 'string' && value['metric'] in SWEEP_METRICS
        ? (value['metric'] as SweepMetric)
        : SWEEP_DEFAULTS.metric,
    symbol: typeof symbol === 'string' && symbol !== '' && symbol.length <= 20 ? symbol : null,
  };
}

function parseEquitySweep(body: unknown): EquitySweepResult {
  if (
    !isRecord(body) ||
    !Array.isArray(body['value']) ||
    !Array.isArray(body['t0']) ||
    !isRecord(body['stats'])
  ) {
    throw new Error('Unexpected /api/planner/equity-sweep response');
  }
  // The shape was checked above; the rest follows the generated schema.
  return body as unknown as EquitySweepResult;
}

export const runEquitySweep = (body: Schemas['EquitySweepRequest'], watch: JobWatch) =>
  runJob('/planner/equity-sweep/job', body, '/planner/equity-sweep/jobs', parseEquitySweep, watch);
