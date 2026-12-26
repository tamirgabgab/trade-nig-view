import { isRecord, type Schemas } from '../api/client.ts';

/**
 * Settings › Equity (DEF9, ADR 0137), in the settings document's own names: a new Equity plan's
 * terms, its Worlds, the assumed CPI, a chart's first Equity compare panel and the display's
 * choices. Every default is the one before DEF9; this is the one copy on this side (the Equity
 * tab's and the panel's defaults are derived from it), checked against the backend's model
 * (`equitySettings.test.ts`). The sanitizer keeps exactly what the backend accepts.
 */

export type EsppDefaults = Required<Schemas['EsppDefaults']>;
export type RsuDefaults = Required<Schemas['RsuDefaults']>;
export type WorldsDefaults = Required<Schemas['WorldsDefaults']>;
export type CompareDefaults = Required<Schemas['CompareDefaults']>;
export type SweepDefaults = Required<Schemas['SweepDefaults']>;
export type EquitySettings = Omit<
  Required<Schemas['Equity']>,
  'espp' | 'rsu' | 'worlds' | 'compare' | 'sweep'
> & {
  espp: EsppDefaults;
  rsu: RsuDefaults;
  worlds: WorldsDefaults;
  compare: CompareDefaults;
  sweep: SweepDefaults;
};
export type OpenView = EquitySettings['open_view'];
export type EquityValues = EquitySettings['values'];

export const EQUITY_SETTINGS_DEFAULTS: EquitySettings = {
  growth_pct: 0,
  points: 2.25,
  insurance: true,
  linkage: 'currency',
  index_symbol: 'SPY',
  // 1 January five years ago (the user's answer, 2026-12-05).
  start_years_back: 5,
  start_month: 1,
  espp: {
    contribution_pct: 15,
    discount_pct: 15,
    offering_months: 6,
    limit: true,
    leftover: 'carry',
    track: '102',
    period_start: 'purchase',
    sale: 'capital',
    hold_years: 3,
  },
  rsu: {
    grant: 10_000,
    grant_in: 'value',
    grants: 5,
    vest_years: 4,
    cliff_months: 12,
    vest_every: 3,
    sale: 'capital',
    hold_years: 3,
  },
  worlds: {
    mode: 'simulate',
    method: 'bootstrap',
    runs: 1_000,
    seed: 1,
    block_months: 12,
    years: 10,
    estimate: true,
    mean_pct: 7,
    sd_pct: 30,
  },
  assumed_cpi_pct: 2,
  add_to_market: false,
  compare: {
    discount_pct: 15,
    lookback_months: 6,
    capital_rate_pct: 25,
    marginal_rate_pct: 47,
    start: 'purchase',
    amount: 10_000,
    unit: 'percent',
    net: true,
  },
  sweep: { months_back: 60, step: 5, holding_months: 24, metric: 'espp_vs_regular' },
  concentration_pct: 10,
  values: 'real',
  open_view: 'espp',
};

/** [min, max] of each number (a path in the section), as the backend's model says. */
export const EQUITY_RANGES: Readonly<Record<string, readonly [number, number]>> = {
  growth_pct: [-50, 100],
  points: [0, 20],
  start_years_back: [0, 25],
  start_month: [1, 12],
  'espp.contribution_pct': [0, 50],
  'espp.discount_pct': [0, 50],
  'espp.offering_months': [1, 27],
  'espp.hold_years': [1, 20],
  'rsu.grant': [0, 1e9],
  'rsu.grants': [1, 20],
  'rsu.vest_years': [1, 10],
  'rsu.cliff_months': [0, 24],
  'rsu.hold_years': [1, 20],
  'worlds.runs': [10, 10_000],
  'worlds.seed': [0, 2_147_483_647],
  'worlds.block_months': [1, 120],
  'worlds.years': [1, 40],
  'worlds.mean_pct': [-50, 100],
  'worlds.sd_pct': [0, 200],
  assumed_cpi_pct: [0, 10],
  'compare.discount_pct': [0, 50],
  'compare.lookback_months': [1, 60],
  'compare.capital_rate_pct': [0, 100],
  'compare.marginal_rate_pct': [0, 100],
  'compare.amount': [0, 1e12],
  'sweep.months_back': [12, 240],
  'sweep.step': [0, 10_000],
  'sweep.holding_months': [1, 120],
  concentration_pct: [1, 50],
};
/** Above the minimum, not at it. */
export const ABOVE: readonly string[] = ['rsu.grant', 'compare.amount', 'sweep.step'];
/** Below the maximum, not at it. */
export const BELOW: readonly string[] = ['compare.capital_rate_pct', 'compare.marginal_rate_pct'];
/** Whole numbers (the fields round what is typed before it is saved). */
export const EQUITY_WHOLE: readonly string[] = [
  'start_years_back',
  'start_month',
  'espp.offering_months',
  'espp.hold_years',
  'rsu.grants',
  'rsu.vest_years',
  'rsu.cliff_months',
  'rsu.hold_years',
  'worlds.runs',
  'worlds.seed',
  'worlds.block_months',
  'worlds.years',
  'compare.lookback_months',
  'sweep.months_back',
  'sweep.holding_months',
];

const SALES = ['quick', 'capital', 'hold', 'keep'] as const;
/** Each choice's options, as the backend's model says. */
export const EQUITY_CHOICES: Readonly<Record<string, readonly (string | number)[]>> = {
  linkage: ['currency', 'cpi'],
  'espp.leftover': ['carry', 'fraction', 'refund'],
  'espp.track': ['102', '3i'],
  'espp.period_start': ['purchase', 'offering'],
  'espp.sale': SALES,
  'rsu.grant_in': ['value', 'shares'],
  'rsu.vest_every': [1, 3, 12],
  'rsu.sale': SALES,
  'worlds.mode': ['simulate', 'history'],
  'worlds.method': ['bootstrap', 'model'],
  'compare.start': ['purchase', 'offering'],
  'compare.unit': ['money', 'percent', 'annual'],
  'sweep.metric': [
    'espp_vs_regular',
    'rsu_vs_regular',
    'net_regular',
    'net_espp',
    'net_rsu',
    'annual_regular',
    'annual_espp',
    'money_regular',
    'money_espp',
    'money_rsu',
    'winner',
  ],
  values: ['real', 'nominal'],
  open_view: ['espp', 'rsu', 'together', 'worlds', 'last'],
};
/** The index's symbol: 1 to 20 characters. */
const SYMBOL_MAX = 20;

/** Whether `v` is a value the backend takes at `path` (`d` is its default). */
function valid(path: string, v: unknown, d: unknown): boolean {
  const options = EQUITY_CHOICES[path];
  if (options !== undefined) return options.includes(v as string | number);
  if (typeof d === 'boolean') return typeof v === 'boolean';
  if (typeof d === 'string') return typeof v === 'string' && v !== '' && v.length <= SYMBOL_MAX;
  // The concentration line: null is Off.
  if (path === 'concentration_pct' && v === null) return true;
  const range = EQUITY_RANGES[path];
  if (typeof v !== 'number' || !Number.isFinite(v) || range === undefined) return false;
  const [lo, hi] = range;
  if (ABOVE.includes(path) ? v <= lo : v < lo) return false;
  if (BELOW.includes(path) ? v >= hi : v > hi) return false;
  return !EQUITY_WHOLE.includes(path) || Number.isInteger(v);
}

function clean(raw: unknown, d: Record<string, unknown>, prefix: string): Record<string, unknown> {
  const r = isRecord(raw) ? raw : {};
  return Object.fromEntries(
    Object.entries(d).map(([k, dv]) => {
      const path = prefix + k;
      if (isRecord(dv)) return [k, clean(r[k], dv, `${path}.`)];
      return [k, valid(path, r[k], dv) ? r[k] : dv];
    }),
  );
}

/** What the backend takes of `raw`, each field on its own; the defaults elsewhere. */
export const sanitizeEquity = (raw: unknown): EquitySettings =>
  clean(raw, EQUITY_SETTINGS_DEFAULTS, '') as EquitySettings;
