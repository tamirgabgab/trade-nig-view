import { useQuery } from '@tanstack/react-query';

import { EQUITY_SETTINGS_DEFAULTS } from '../store/equitySettings.ts';
import { apiPost, isRecord, type Schemas } from './client.ts';
import { sanitizeSweep, SWEEP_DEFAULTS, type EquitySweep } from './equitySweep.ts';

/**
 * The chart's Equity compare panel (ES3a, ADR 0109): a regular buyer, an ESPP buyer and an RSU
 * holder from one bar t0. The settings are the layout's `equity_compare` as the backend names it
 * (snake_case: the same object goes to the layout and, with the chart's symbol, to the endpoint).
 */
export type EquityCompare = Omit<Schemas['EquityCompareSettings'], 'sale_time' | 'sweep'> & {
  time: number | null;
  /** The sweep's case on the chart (ES3c): its sale bar, a "Sale" line and the card read there. */
  sale_time: number | null;
  sweep: EquitySweep;
};
export type EquityCompareResult = Schemas['EquityCompareResponse'];
export type EquitySource = EquityCompare['source'];

export const EQUITY_SOURCES: readonly { id: EquitySource; label: string }[] = [
  { id: 'close', label: 'Close' },
  { id: 'open', label: 'Open' },
  { id: 'hl2', label: '(H+L)/2' },
  { id: 'oc2', label: '(O+C)/2' },
];

/** The app's Compare (Settings › Equity's defaults, the one copy). */
const COMPARE = EQUITY_SETTINGS_DEFAULTS.compare;

export const EQUITY_COMPARE_DEFAULTS: EquityCompare = {
  time: null,
  sale_time: null,
  sweep: SWEEP_DEFAULTS,
  discount: COMPARE.discount_pct,
  lookback_months: COMPARE.lookback_months,
  source: 'close',
  rsu_source: 'close',
  capital_rate: COMPARE.capital_rate_pct / 100,
  marginal_rate: COMPARE.marginal_rate_pct / 100,
  start: COMPARE.start,
  vesting: false,
  vesting_months: 12,
  same_amount: false,
  amount: COMPARE.amount,
  p: 0,
  q: 1,
  unit: COMPARE.unit,
  net: COMPARE.net,
  regular_breakeven: false,
  rsu_breakeven: false,
  show_regular: true,
  show_espp: true,
  show_rsu: true,
};

/** Each number's bounds, as the backend's (`app.models.layouts.EquityCompareSettings`). */
export const EQUITY_BOUNDS = {
  discount: [0, 50],
  lookback_months: [1, 60],
  capital_rate: [0, 0.99],
  marginal_rate: [0, 0.99],
  vesting_months: [0, 48],
  amount: [0.01, 1e12],
  p: [-0.5, 5],
  q: [0, 10],
} as const satisfies Partial<Record<keyof EquityCompare, readonly [number, number]>>;

const ENUMS: Partial<Record<keyof EquityCompare, readonly string[]>> = {
  source: EQUITY_SOURCES.map((s) => s.id),
  rsu_source: EQUITY_SOURCES.map((s) => s.id),
  start: ['purchase', 'offering'],
  unit: ['money', 'percent', 'annual'],
};

/** A stored panel state (a layout's, a saved chart's): a field of the wrong kind or out of its
 *  bounds reads as its default; anything but an object is null (no panel state). */
export function sanitizeEquityCompare(value: unknown): EquityCompare | null {
  if (!isRecord(value)) return null;
  const out: Record<string, unknown> = { ...EQUITY_COMPARE_DEFAULTS };
  for (const [key, fallback] of Object.entries(EQUITY_COMPARE_DEFAULTS)) {
    const v = value[key];
    const bounds = (EQUITY_BOUNDS as Record<string, readonly [number, number]>)[key];
    const options = ENUMS[key as keyof EquityCompare];
    if (key === 'time' || key === 'sale_time') {
      out[key] = typeof v === 'number' && v >= 0 ? v : null;
    } else if (key === 'sweep') out[key] = sanitizeSweep(v);
    else if (bounds !== undefined) {
      out[key] = typeof v === 'number' && v >= bounds[0] && v <= bounds[1] ? v : fallback;
    } else if (options !== undefined) out[key] = options.includes(v as string) ? v : fallback;
    else out[key] = typeof v === 'boolean' ? v : fallback;
  }
  return out as EquityCompare;
}

/** The comparison of one chart. No replay cut: each bar's values read only bars up to it, so a
 *  replay hides the later ones on the chart. */
interface EquityCompareQuery {
  symbol: string;
  interval: string;
  adjusted: boolean;
  /** The chart's extended hours: the response's bars are matched to the chart's by time. */
  extended: boolean;
  settings: EquityCompare & { time: number };
}

/** The terms the comparison and the sweep share (`EquityTermsRequest`). */
function equityTerms(s: EquityCompare) {
  return {
    discount: s.discount,
    lookback_months: s.lookback_months,
    source: s.source,
    rsu_source: s.rsu_source,
    capital_rate: s.capital_rate,
    marginal_rate: s.marginal_rate,
    start: s.start,
    vesting_months: s.vesting ? s.vesting_months : null,
    amount: s.same_amount ? s.amount : null,
    p: s.p,
    q: s.q,
  };
}

export function equityCompareBody(q: EquityCompareQuery): Schemas['EquityCompareRequest'] {
  return {
    symbol: q.symbol,
    interval: q.interval as Schemas['EquityCompareRequest']['interval'],
    adjusted: q.adjusted,
    extended: q.extended,
    time: q.settings.time,
    ...equityTerms(q.settings),
  };
}

/** The Sweep tab's request (ES3c), always on the daily bars, of the employer's other stock if
 *  picked. A term a swept parameter replaces is left at a constant (a case shown on the chart
 *  sets it), so the request, and the results' freshness, follow only what the sweep reads. */
export function equitySweepBody(
  symbol: string,
  adjusted: boolean,
  s: EquityCompare,
): Schemas['EquitySweepRequest'] {
  const w = s.sweep;
  const swept = (p: string) => w.x.param === p || w.y?.param === p;
  const terms = equityTerms(s);
  const sale = swept('holding') || swept('sale') ? null : w.sale;
  const held = !swept('holding') && !swept('sale') && sale === null;
  return {
    symbol: w.symbol ?? symbol,
    adjusted,
    time: swept('t0') ? null : s.time,
    ...terms,
    marginal_rate: swept('marginal') ? EQUITY_COMPARE_DEFAULTS.marginal_rate : terms.marginal_rate,
    vesting_months: swept('vesting') ? null : terms.vesting_months,
    // The break-even's p and q are the card's, not the sweep's.
    p: EQUITY_COMPARE_DEFAULTS.p,
    q: EQUITY_COMPARE_DEFAULTS.q,
    sweep: {
      ...w,
      sale,
      holding_months: held ? w.holding_months : SWEEP_DEFAULTS.holding_months,
    },
  };
}

function parseEquityCompare(body: unknown): EquityCompareResult {
  if (
    !isRecord(body) ||
    !Array.isArray(body['time']) ||
    typeof body['e0'] !== 'number' ||
    !isRecord(body['espp']) ||
    !isRecord(body['regular'])
  ) {
    throw new Error('Unexpected /api/planner/equity-compare response');
  }
  // The shape was checked above; the rest follows the generated schema.
  return body as unknown as EquityCompareResult;
}

/** The comparison of `query` (null: no t0 picked). The panel and the chart share it by key. */
export function useEquityCompare(query: EquityCompareQuery | null) {
  return useQuery({
    queryKey: ['equity-compare', query === null ? null : equityCompareBody(query)],
    enabled: query !== null,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) => {
      if (query === null) throw new Error('no equity compare query');
      return apiPost('/planner/equity-compare', equityCompareBody(query), parseEquityCompare, {
        signal,
      });
    },
  });
}
