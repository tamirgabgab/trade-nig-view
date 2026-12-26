import {
  EQUITY_SETTINGS_DEFAULTS,
  EQUITY_WHOLE,
  sanitizeEquity,
  type EquitySettings,
} from './equitySettings.ts';
import { getPath, setPath, type Fields } from './plannerFollow.ts';

/**
 * The Equity tab follows Settings › Equity (DEF9, ADR 0137), as the Planner's forms follow
 * Settings › Planner (DEF8, `plannerFollow.ts`): each field below holds Settings' value until
 * the user types one of its own. Two fields are in other units than Settings': a plan's start
 * year (Settings keeps the years back from this year) and the chart panel's rates (fractions
 * there, % in Settings), so a value goes through `toForm` and `toSettings`.
 */

/** The Equity tab's fields (`EquityData`'s paths) and the Settings › Equity field of each. The
 *  stocks, the salary and the savings are the user's own, not settings. RSU's start comes first:
 *  both starts save into one setting, and ESPP's, the later, is the one kept. */
export const PLAN_FIELDS: Fields = {
  growthPct: 'growth_pct',
  points: 'points',
  insurance: 'insurance',
  linkage: 'linkage',
  indexSymbol: 'index_symbol',
  'rsuPlan.startYear': 'start_years_back',
  'rsuPlan.startMonth': 'start_month',
  'rsuPlan.grant': 'rsu.grant',
  'rsuPlan.grantIn': 'rsu.grant_in',
  'rsuPlan.grants': 'rsu.grants',
  'rsuPlan.vestYears': 'rsu.vest_years',
  'rsuPlan.cliffMonths': 'rsu.cliff_months',
  'rsuPlan.vestEvery': 'rsu.vest_every',
  'rsuPlan.sale': 'rsu.sale',
  'rsuPlan.holdYears': 'rsu.hold_years',
  'esppPlan.startYear': 'start_years_back',
  'esppPlan.startMonth': 'start_month',
  'esppPlan.contributionPct': 'espp.contribution_pct',
  'esppPlan.discountPct': 'espp.discount_pct',
  'esppPlan.offeringMonths': 'espp.offering_months',
  'esppPlan.limit': 'espp.limit',
  'esppPlan.leftover': 'espp.leftover',
  'esppPlan.track': 'espp.track',
  'esppPlan.periodStart': 'espp.period_start',
  'esppPlan.sale': 'espp.sale',
  'esppPlan.holdYears': 'espp.hold_years',
  'worlds.mode': 'worlds.mode',
  'worlds.method': 'worlds.method',
  'worlds.runs': 'worlds.runs',
  'worlds.seed': 'worlds.seed',
  'worlds.blockMonths': 'worlds.block_months',
  'worlds.years': 'worlds.years',
  'worlds.estimate': 'worlds.estimate',
  'worlds.meanPct': 'worlds.mean_pct',
  'worlds.sdPct': 'worlds.sd_pct',
};
export const PLAN_PATHS = Object.keys(PLAN_FIELDS);

/** What the plan's Save as my default writes: one start, the ESPP's (the RSU's when only the RSU
 *  has a stock); the other plan's start stays its own. */
export function planSavePaths(form: { espp: string | null; rsu: string | null }): string[] {
  const other = form.espp === null && form.rsu !== null ? 'esppPlan.' : 'rsuPlan.';
  return PLAN_PATHS.filter(
    (path) => !(path.startsWith(other) && (PLAN_FIELDS[path] ?? '').startsWith('start_')),
  );
}

/** The chart's Equity compare panel (`EquityCompare`'s paths): its Compare and its Sweep. The
 *  step is of a date axis (Purchase day, Sale day) only. */
export const PANEL_FIELDS: Fields = {
  discount: 'compare.discount_pct',
  lookback_months: 'compare.lookback_months',
  capital_rate: 'compare.capital_rate_pct',
  marginal_rate: 'compare.marginal_rate_pct',
  start: 'compare.start',
  amount: 'compare.amount',
  unit: 'compare.unit',
  net: 'compare.net',
  'sweep.months_back': 'sweep.months_back',
  'sweep.x.step': 'sweep.step',
  'sweep.holding_months': 'sweep.holding_months',
  'sweep.metric': 'sweep.metric',
};
export const PANEL_PATHS = Object.keys(PANEL_FIELDS);

const YEARS_BACK = 'start_years_back';
const RATES: readonly string[] = ['compare.capital_rate_pct', 'compare.marginal_rate_pct'];
const DATE_AXES: readonly unknown[] = ['t0', 'sale'];

/** Settings' `key` in the form's units (`year`: this year). */
export function toForm(key: string, v: unknown, year: number): unknown {
  if (typeof v !== 'number') return v;
  if (key === YEARS_BACK) return year - v;
  return RATES.includes(key) ? v / 100 : v;
}

/** The form's value in Settings' units, a whole number rounded. */
export function toSettings(key: string, v: unknown, year: number): unknown {
  if (typeof v !== 'number') return v;
  // A fraction's float (0.29 * 100 is 28.999…) is read to the millionth of a %.
  const out = key === YEARS_BACK ? year - v : RATES.includes(key) ? Math.round(v * 1e8) / 1e6 : v;
  return EQUITY_WHOLE.includes(key) ? Math.round(out) : out;
}

/** Whether `path` is one of `form`'s: the Sweep's step only on a date axis. */
const has = (form: unknown, path: string) =>
  path !== 'sweep.x.step' || DATE_AXES.includes(getPath(form, 'sweep.x.param'));

/** `form` with every field of `paths` at Settings' value. */
export function withEquity<T>(
  form: T,
  paths: readonly string[],
  fields: Fields,
  s: EquitySettings,
  year: number,
): T {
  return paths.reduce((out, path) => {
    const key = fields[path];
    return key === undefined || !has(out, path)
      ? out
      : setPath(out, path, toForm(key, getPath(s, key), year));
  }, form);
}

/** The fields of `form` at the app's default before DEF9: a form stored before DEF9, or a fresh
 *  one, follows Settings with them; one typed away from it keeps its value. */
export const equityAtDefault = (form: unknown, fields: Fields, year: number) =>
  Object.keys(fields).filter((path) => {
    const key = fields[path] ?? '';
    return Object.is(
      getPath(form, path),
      toForm(key, getPath(EQUITY_SETTINGS_DEFAULTS, key), year),
    );
  });

/** Settings › Equity with `paths` of `form` saved into it, or (`reset`) back at the app's
 *  defaults; a value Settings does not take stays as it was. `taken`: the paths written;
 *  `refused`: the ones not. */
export function writeEquity(
  s: EquitySettings,
  form: unknown,
  paths: readonly string[],
  fields: Fields,
  year: number,
  reset = false,
): { settings: EquitySettings; taken: string[]; refused: string[] } {
  const own = paths.filter((path) => fields[path] !== undefined && has(form, path));
  const next = own.reduce((out, path) => {
    const key = fields[path] ?? '';
    const v = reset
      ? getPath(EQUITY_SETTINGS_DEFAULTS, key)
      : toSettings(key, getPath(form, path), year);
    return setPath(out, key, v);
  }, s);
  const clean = sanitizeEquity(next);
  const taken = own.filter((path) => {
    const key = fields[path] ?? '';
    return Object.is(getPath(clean, key), getPath(next, key));
  });
  const refused = own.filter((path) => !taken.includes(path));
  const settings = refused.reduce((out, path) => {
    const key = fields[path] ?? '';
    return setPath(out, key, getPath(s, key));
  }, next);
  return { settings, taken, refused };
}
