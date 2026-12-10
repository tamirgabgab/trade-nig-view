import { describe, expect, it } from 'vitest';

import openapi from '../api/openapi.json?raw';
import { SWEEP_DEFAULTS, SWEEP_PARAMS } from '../api/equitySweep.ts';
import { EQUITY_COMPARE_DEFAULTS } from '../api/equityCompare.ts';
import {
  ABOVE,
  BELOW,
  EQUITY_CHOICES,
  EQUITY_RANGES,
  EQUITY_SETTINGS_DEFAULTS,
  EQUITY_WHOLE,
  sanitizeEquity,
  type EquitySettings,
} from './equitySettings.ts';
import { EQUITY_DEFAULTS, RUNS_MAX, RUNS_MIN, SALARY_MAX } from './equityStore.ts';
import { getPath } from './plannerFollow.ts';
import { sanitizePersisted } from './settingsStore.ts';

interface Property {
  default?: unknown;
  enum?: unknown[];
  type?: string;
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  exclusiveMaximum?: number;
  anyOf?: Property[];
  $ref?: string;
}
const schemas = (
  JSON.parse(openapi) as {
    components: { schemas: Record<string, { properties: Record<string, Property> }> };
  }
).components.schemas;

/** `path`'s property in `schema`, through the sections' `$ref`s. */
function property(path: string, schema = 'Equity'): Property {
  const [key = '', ...rest] = path.split('.');
  const p = schemas[schema]?.properties[key];
  if (p === undefined) throw new Error(`${schema}.${key} is not in the API`);
  if (rest.length === 0) return p.anyOf?.find((a) => a.type !== 'null') ?? p;
  return property(rest.join('.'), p.$ref?.split('/').at(-1));
}
/** Every value's path (the sections' leaves). */
const leaves = (tree: object, prefix = ''): string[] =>
  Object.entries(tree).flatMap(([k, v]) =>
    typeof v === 'object' && v !== null ? leaves(v as object, `${prefix}${k}.`) : [prefix + k],
  );

/** The backend's model is the one source; this copy must say the same (DEF9, ADR 0137). */
describe('Settings › Equity says what the backend says', () => {
  it('every default', () => {
    for (const path of leaves(EQUITY_SETTINGS_DEFAULTS)) {
      const own = schemas.Equity?.properties[path.split('.')[0] ?? ''];
      // A section's own defaults are on its fields; the top level's on the field itself.
      const d = path.includes('.') ? property(path).default : own?.default;
      expect(d, path).toEqual(getPath(EQUITY_SETTINGS_DEFAULTS, path));
    }
  });

  it('every range, open end and whole number', () => {
    for (const [path, [lo, hi]] of Object.entries(EQUITY_RANGES)) {
      const p = property(path);
      expect(ABOVE.includes(path) ? p.exclusiveMinimum : p.minimum, path).toBe(lo);
      expect(BELOW.includes(path) ? p.exclusiveMaximum : p.maximum, path).toBe(hi);
      expect(p.type === 'integer', path).toBe(EQUITY_WHOLE.includes(path));
    }
    for (const path of EQUITY_WHOLE) expect(EQUITY_RANGES[path], path).toBeDefined();
  });

  it('every choice', () => {
    for (const [path, options] of Object.entries(EQUITY_CHOICES)) {
      expect(property(path).enum?.map(String).sort(), path).toEqual(options.map(String).sort());
    }
  });

  it('the forms’ bounds are the endpoints’', () => {
    expect(property('salary', 'EquityPlanRequest').maximum).toBe(SALARY_MAX);
    const runs = property('runs', 'EquityWorldsRequest');
    expect([runs.minimum, runs.maximum]).toEqual([RUNS_MIN, RUNS_MAX]);
  });

  it('a new plan and a first panel open with the defaults before DEF9', () => {
    const year = new Date().getFullYear();
    expect(EQUITY_DEFAULTS.esppPlan).toMatchObject({
      startYear: year - 5,
      startMonth: 1,
      contributionPct: 15,
      offeringMonths: 6,
    });
    expect(EQUITY_DEFAULTS.rsuPlan).toMatchObject({ startYear: year - 5, grant: 10_000 });
    expect(EQUITY_DEFAULTS.worlds).toMatchObject({ runs: 1000, seed: 1, blockMonths: 12 });
    expect([EQUITY_DEFAULTS.points, EQUITY_DEFAULTS.indexSymbol]).toEqual([2.25, 'SPY']);
    expect(EQUITY_COMPARE_DEFAULTS).toMatchObject({
      discount: 15,
      lookback_months: 6,
      capital_rate: 0.25,
      marginal_rate: 0.47,
      amount: 10_000,
    });
    expect(SWEEP_DEFAULTS).toMatchObject({ months_back: 60, holding_months: 24 });
    expect([SWEEP_PARAMS.t0.axis.step, SWEEP_PARAMS.sale.axis.step]).toEqual([5, 5]);
  });
});

describe('sanitizeEquity', () => {
  const mine: EquitySettings = {
    ...EQUITY_SETTINGS_DEFAULTS,
    start_years_back: 3,
    espp: { ...EQUITY_SETTINGS_DEFAULTS.espp, sale: 'hold', offering_months: 12 },
    rsu: { ...EQUITY_SETTINGS_DEFAULTS.rsu, vest_every: 12 },
    worlds: { ...EQUITY_SETTINGS_DEFAULTS.worlds, runs: 200, seed: 9 },
    assumed_cpi_pct: 3.5,
    add_to_market: true,
    compare: { ...EQUITY_SETTINGS_DEFAULTS.compare, marginal_rate_pct: 35 },
    sweep: { ...EQUITY_SETTINGS_DEFAULTS.sweep, months_back: 36 },
    concentration_pct: null,
    open_view: 'last',
  };

  it('keeps what the backend takes', () => {
    expect(sanitizeEquity(undefined)).toEqual(EQUITY_SETTINGS_DEFAULTS);
    expect(sanitizeEquity(mine)).toEqual(mine);
  });

  it('puts back each value it does not, on its own', () => {
    const bad = sanitizeEquity({
      ...mine,
      start_years_back: 26,
      index_symbol: '',
      espp: { ...mine.espp, offering_months: 6.5, sale: 'later' },
      rsu: { ...mine.rsu, grant: 0, vest_every: 2 },
      worlds: { ...mine.worlds, runs: 9, seed: -1 },
      compare: { ...mine.compare, marginal_rate_pct: 100 },
      sweep: { ...mine.sweep, step: 0, months_back: 241 },
      concentration_pct: 0,
      values: 'both',
    });
    const D = EQUITY_SETTINGS_DEFAULTS;
    expect(bad).toEqual({
      ...mine,
      start_years_back: D.start_years_back,
      espp: { ...mine.espp, offering_months: D.espp.offering_months, sale: D.espp.sale },
      rsu: { ...mine.rsu, grant: D.rsu.grant, vest_every: D.rsu.vest_every },
      worlds: { ...mine.worlds, runs: D.worlds.runs, seed: D.worlds.seed },
      compare: { ...mine.compare, marginal_rate_pct: D.compare.marginal_rate_pct },
      sweep: { ...mine.sweep, step: D.sweep.step, months_back: D.sweep.months_back },
      concentration_pct: D.concentration_pct,
    });
  });

  it('a settings document from before DEF9 (no equity) reads the defaults', () => {
    expect(sanitizePersisted({ planner: {} }).equity).toEqual(EQUITY_SETTINGS_DEFAULTS);
  });
});
