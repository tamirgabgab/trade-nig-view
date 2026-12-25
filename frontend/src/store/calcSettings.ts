import { isRecord, type Schemas } from '../api/client.ts';
import type { CostSettings } from '../api/backtest.ts';
import { oneOf } from '../components/formatNumber.ts';

/**
 * Settings › Calculations and Backtests (DEF6, ADR 0131), in the settings document's own names.
 * Every default is the app's behaviour before DEF6; the copies here are checked against the
 * backend's model (`app.models.calc`, `calcSettings.test.ts`). The sanitizers keep exactly what
 * the backend accepts, so a save is never refused for a value of these sections.
 */

export type Calc = Required<Schemas['Calc']>;
export type Calculations = Required<Schemas['Calculations']>;
export type StrategySizing = Required<Schemas['Sizing']>;
export type StartProfile = Schemas['ProfileId'] | 'last';
export type Backtests = Required<Omit<Schemas['Backtests'], 'sizing' | 'profile'>> & {
  sizing: StrategySizing;
  profile: StartProfile;
};

export const ANNUALISATIONS = ['measured', 'calendar_365', 'trading_252'] as const;
export const SIGMAS = ['sample', 'population'] as const;
export const VAR_LEVEL_CHOICES = [0.8, 0.9, 0.95, 0.975, 0.99, 0.995] as const;
export const MAX_VAR_LEVELS = 3;
export const DRAWS_CHOICES = [200, 500, 1_000, 2_000, 5_000, 10_000] as const;
export const SPREADS = ['off', 'quoted', 'paid'] as const;
export const SIZING_KINDS = ['equity', 'units', 'money', 'risk', 'volatility'] as const;
export const START_PROFILES = ['day', 'swing', 'position', 'long_term', 'last'] as const;
/** The profile Strategy and the shared profile open on, by default. */
export const START_PROFILE: Schemas['ProfileId'] = 'position';

/** [min, max] of each number, as the backend's model says (capital and sizing: above the min). */
export const CALC_RANGES = {
  risk_free_pct: [0, 20],
  risk_fall_pct: [10, 100],
  passport_keep_pct: [10, 100],
  seed: [0, 2 ** 31 - 1],
  holdout_pct: [10, 50],
  min_trades: [10, 200],
  capital: [0, 1e12],
  cost_pct: [0, 5],
  crypto_cost_pct: [0, 5],
  per_unit: [0, 1_000],
  per_fill: [0, 1_000_000],
  slippage_bps: [0, 1_000],
} as const;
type Ranged = keyof typeof CALC_RANGES;
/** Whole numbers only. */
const WHOLE: readonly Ranged[] = [
  'seed',
  'holdout_pct',
  'min_trades',
  'risk_fall_pct',
  'passport_keep_pct',
];
/** Above the minimum, not at it. */
const ABOVE: readonly Ranged[] = ['capital'];

/** What a request without a `calc`, and a run from before BT1, was computed with. */
export const DEFAULT_CALC: Calc = {
  annualisation: 'measured',
  risk_free_pct: 0,
  sigma: 'sample',
  cash_interest: false,
};

/** BT1 (ADR 0259): a new run's idle cash earns 2% a year. */
export const CALCULATIONS_DEFAULTS: Calculations = {
  ...DEFAULT_CALC,
  risk_free_pct: 2,
  cash_interest: true,
  risk_fall_pct: 50,
  passport_keep_pct: 50,
  var_levels: [0.9, 0.95, 0.99],
  draws: 1_000,
  seed: 0,
  holdout_pct: 30,
  min_trades: 30,
};

export const BACKTESTS_DEFAULTS: Backtests = {
  capital: 100_000,
  cost_pct: 0.05,
  crypto_cost_pct: 0.25,
  per_unit: 0,
  per_fill: 0,
  slippage_bps: 0,
  spread: 'quoted',
  auction_fills: false,
  sizing: { kind: 'equity', value: 100, var_cap: null, forecast: 'har' },
  profile: START_PROFILE,
};

function ranged(key: Ranged, v: unknown): number | undefined {
  const [lo, hi] = CALC_RANGES[key];
  if (typeof v !== 'number' || !Number.isFinite(v) || v > hi) return undefined;
  if (ABOVE.includes(key) ? v <= lo : v < lo) return undefined;
  return WHOLE.includes(key) && !Number.isInteger(v) ? undefined : v;
}

/** 1-3 of the choices, each once, in order; else the default three. */
function varLevels(v: unknown): number[] {
  if (!Array.isArray(v) || v.length === 0 || v.length > MAX_VAR_LEVELS) {
    return CALCULATIONS_DEFAULTS.var_levels;
  }
  const known = v.filter((x): x is number => VAR_LEVEL_CHOICES.some((c) => c === x));
  return known.length === v.length && new Set(known).size === known.length
    ? [...known].sort((a, b) => a - b)
    : CALCULATIONS_DEFAULTS.var_levels;
}

/** Calculations saved before BT1 with the rate at its old default, 0: the new default. */
export const withNewRate = <T extends { risk_free_pct?: unknown }>(c: T): T =>
  c.risk_free_pct === 0 ? { ...c, risk_free_pct: CALCULATIONS_DEFAULTS.risk_free_pct } : c;

export function sanitizeCalculations(raw: unknown): Calculations {
  const r = isRecord(raw) ? raw : {};
  const D = CALCULATIONS_DEFAULTS;
  return {
    annualisation: oneOf(ANNUALISATIONS, r['annualisation'], D.annualisation),
    risk_free_pct: ranged('risk_free_pct', r['risk_free_pct']) ?? D.risk_free_pct,
    sigma: oneOf(SIGMAS, r['sigma'], D.sigma),
    cash_interest: typeof r['cash_interest'] === 'boolean' ? r['cash_interest'] : D.cash_interest,
    risk_fall_pct: ranged('risk_fall_pct', r['risk_fall_pct']) ?? D.risk_fall_pct,
    passport_keep_pct: ranged('passport_keep_pct', r['passport_keep_pct']) ?? D.passport_keep_pct,
    var_levels: varLevels(r['var_levels']),
    draws: DRAWS_CHOICES.find((d) => d === r['draws']) ?? D.draws,
    seed: ranged('seed', r['seed']) ?? D.seed,
    holdout_pct: ranged('holdout_pct', r['holdout_pct']) ?? D.holdout_pct,
    min_trades: ranged('min_trades', r['min_trades']) ?? D.min_trades,
  };
}

/** The limits of each sizing kind's value (`app.backtest.strategy.Sizing`). */
const SIZING_MAX = { equity: 100, units: 1e12, money: 1e12, risk: 100, volatility: 1e12 } as const;

function sizing(v: unknown): StrategySizing {
  const D = BACKTESTS_DEFAULTS.sizing;
  if (!isRecord(v)) return D;
  const kind = oneOf(SIZING_KINDS, v['kind'], D.kind);
  const value = v['value'];
  const cap = v['var_cap'];
  return {
    kind,
    value:
      typeof value === 'number' && value > 0 && value <= SIZING_MAX[kind]
        ? value
        : kind === D.kind
          ? D.value
          : 1,
    var_cap: typeof cap === 'number' && cap > 0 && cap <= 100 ? cap : null,
    // The backend takes HAR-RV only for volatility sizing.
    forecast:
      kind === 'volatility' ? oneOf(['har', 'har_rv'] as const, v['forecast'], D.forecast) : 'har',
  };
}

export function sanitizeBacktests(raw: unknown): Backtests {
  const r = isRecord(raw) ? raw : {};
  const D = BACKTESTS_DEFAULTS;
  return {
    capital: ranged('capital', r['capital']) ?? D.capital,
    cost_pct: ranged('cost_pct', r['cost_pct']) ?? D.cost_pct,
    crypto_cost_pct: ranged('crypto_cost_pct', r['crypto_cost_pct']) ?? D.crypto_cost_pct,
    per_unit: ranged('per_unit', r['per_unit']) ?? D.per_unit,
    per_fill: ranged('per_fill', r['per_fill']) ?? D.per_fill,
    slippage_bps: ranged('slippage_bps', r['slippage_bps']) ?? D.slippage_bps,
    spread: oneOf(SPREADS, r['spread'], D.spread),
    auction_fills: r['auction_fills'] === true,
    sizing: sizing(r['sizing']),
    profile: oneOf(START_PROFILES, r['profile'], D.profile),
  };
}

/**
 * Settings › Backtests' start-up profile, from this browser's copy of the settings: the profile
 * stores read it as they load, before the settings store can be imported (it would loop back
 * through them).
 */
export function storedStartProfile(): StartProfile {
  try {
    const kept: unknown = JSON.parse(localStorage.getItem('chartlab.settings') ?? 'null');
    const state = isRecord(kept) ? kept['state'] : undefined;
    return sanitizeBacktests(isRecord(state) ? state['backtests'] : undefined).profile;
  } catch {
    return BACKTESTS_DEFAULTS.profile;
  }
}

/** A run's `calc`: Settings › Calculations' metric fields. */
export const calcOf = (c: Calculations): Calc => ({
  annualisation: c.annualisation,
  risk_free_pct: c.risk_free_pct,
  sigma: c.sigma,
  cash_interest: c.cash_interest,
});

/** What a leaderboard run and a paper agent take of it (BT1): the interest on idle cash, whose rate
 *  is then their Sharpe's hurdle too. Off: no rate at all, as before BT1. */
export const interestOf = (c: Calculations): Calc =>
  c.cash_interest
    ? { ...DEFAULT_CALC, risk_free_pct: c.risk_free_pct, cash_interest: true }
    : DEFAULT_CALC;

export const isDefaultCalc = (c: Calc): boolean =>
  c.annualisation === DEFAULT_CALC.annualisation &&
  c.risk_free_pct === DEFAULT_CALC.risk_free_pct &&
  c.sigma === DEFAULT_CALC.sigma &&
  c.cash_interest === DEFAULT_CALC.cash_interest;

/** A form's costs as Settings › Backtests fills them (a coin's commission for a crypto symbol). */
export function formCosts(
  b: Backtests,
  crypto: boolean,
): Omit<CostSettings, 'slippage_range_pct' | 'borrow_pct'> {
  return {
    capital: b.capital,
    cost_pct: crypto ? b.crypto_cost_pct : b.cost_pct,
    per_unit: b.per_unit,
    per_fill: b.per_fill,
    slippage_bps: b.slippage_bps,
    spread: b.spread,
    auction_fills: b.auction_fills,
  };
}
