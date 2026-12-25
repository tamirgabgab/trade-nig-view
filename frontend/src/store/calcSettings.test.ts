import { describe, expect, it } from 'vitest';

import openapi from '../api/openapi.json?raw';
import {
  ANNUALISATIONS,
  BACKTESTS_DEFAULTS,
  CALC_RANGES,
  CALCULATIONS_DEFAULTS,
  DRAWS_CHOICES,
  SIGMAS,
  SIZING_KINDS,
  SPREADS,
  START_PROFILES,
  calcOf,
  DEFAULT_CALC,
  interestOf,
  isDefaultCalc,
  sanitizeBacktests,
  sanitizeCalculations,
} from './calcSettings.ts';

interface Property {
  default?: unknown;
  enum?: unknown[];
  const?: unknown;
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  anyOf?: Property[];
}
const schemas = (
  JSON.parse(openapi) as {
    components: { schemas: Record<string, { properties: Record<string, Property> }> };
  }
).components.schemas;
const property = (schema: string, field: string): Property => {
  const p = schemas[schema]?.properties[field];
  if (p === undefined) throw new Error(`${schema}.${field} is not in the API`);
  return p;
};

/** The backend's model is the one source; these copies must say the same (DEF6, ADR 0131). */
describe('Calculations and Backtests say what the backend says', () => {
  it('every default', () => {
    for (const [field, value] of Object.entries(CALCULATIONS_DEFAULTS)) {
      expect(property('Calculations', field).default, field).toEqual(value);
    }
    for (const [field, value] of Object.entries(BACKTESTS_DEFAULTS)) {
      if (field === 'sizing') continue;
      expect(property('Backtests', field).default, field).toEqual(value);
    }
    for (const [field, value] of Object.entries(BACKTESTS_DEFAULTS.sizing)) {
      expect(property('Sizing', field).default ?? null, field).toEqual(value);
    }
  });

  it('every range and every choice', () => {
    for (const [field, [lo, hi]] of Object.entries(CALC_RANGES)) {
      const p = property(field in CALCULATIONS_DEFAULTS ? 'Calculations' : 'Backtests', field);
      expect([p.minimum ?? p.exclusiveMinimum, p.maximum], field).toEqual([lo, hi]);
    }
    expect(property('Calculations', 'annualisation').enum).toEqual([...ANNUALISATIONS]);
    expect(property('Calculations', 'sigma').enum).toEqual([...SIGMAS]);
    expect(property('Backtests', 'spread').enum).toEqual([...SPREADS]);
    expect(property('Sizing', 'kind').enum).toEqual([...SIZING_KINDS]);
    const profile = property('Backtests', 'profile').anyOf ?? [];
    expect([...(profile[0]?.enum ?? []), profile[1]?.const]).toEqual([...START_PROFILES]);
    // The draws' and the levels' choices are checked by a validator, not the schema: the API's
    // 422 tests hold them (backend/tests/api/test_calc_defaults.py).
    expect(DRAWS_CHOICES).toContain(CALCULATIONS_DEFAULTS.draws);
  });
});

describe('the sanitizers keep only what the backend accepts', () => {
  it('nothing: the defaults', () => {
    expect(sanitizeCalculations(undefined)).toEqual(CALCULATIONS_DEFAULTS);
    expect(sanitizeBacktests(null)).toEqual(BACKTESTS_DEFAULTS);
  });

  it('a value out of range or of a wrong kind falls back alone', () => {
    const c = sanitizeCalculations({
      risk_free_pct: 21,
      sigma: 'population',
      var_levels: [0.99, 0.8],
      draws: 300,
      seed: 1.5,
      holdout_pct: 20,
      min_trades: 5,
      cash_interest: 'yes',
      risk_fall_pct: 5,
      passport_keep_pct: 101,
    });
    expect(c).toEqual({
      ...CALCULATIONS_DEFAULTS,
      sigma: 'population',
      var_levels: [0.8, 0.99],
      holdout_pct: 20,
    });
    for (const bad of [[], [0.85], [0.9, 0.9], [0.8, 0.9, 0.95, 0.99]]) {
      expect(sanitizeCalculations({ var_levels: bad }).var_levels).toEqual([0.9, 0.95, 0.99]);
    }
    const b = sanitizeBacktests({
      capital: 0,
      cost_pct: 0.1,
      slippage_bps: 1001,
      spread: 'off',
      profile: 'last',
      sizing: { kind: 'equity', value: 150 },
    });
    expect(b).toEqual({
      ...BACKTESTS_DEFAULTS,
      cost_pct: 0.1,
      spread: 'off',
      profile: 'last',
      sizing: { kind: 'equity', value: 100, var_cap: null, forecast: 'har' },
    });
    // HAR-RV only with volatility sizing, as the backend accepts.
    const rv = (kind: string) =>
      sanitizeBacktests({ sizing: { kind, value: 10, forecast: 'har_rv' } }).sizing.forecast;
    expect([rv('equity'), rv('volatility')]).toEqual(['har', 'har_rv']);
  });

  it("a run's calc is sent only when it is not the API's own default", () => {
    // BT1: the API's own default pays no interest; Settings' does.
    const off = { ...CALCULATIONS_DEFAULTS, risk_free_pct: 0, cash_interest: false };
    expect(isDefaultCalc(calcOf(off))).toBe(true);
    expect(isDefaultCalc(calcOf({ ...off, risk_free_pct: 2 }))).toBe(false);
    expect(isDefaultCalc(calcOf({ ...off, cash_interest: true }))).toBe(false);
    expect(calcOf({ ...CALCULATIONS_DEFAULTS, seed: 9 })).toEqual({
      annualisation: 'measured',
      risk_free_pct: 2,
      sigma: 'sample',
      cash_interest: true,
    });
    for (const [field, value] of Object.entries(DEFAULT_CALC)) {
      expect(property('Calc', field).default, field).toEqual(value);
    }
  });
});

describe('What a leaderboard run and a paper agent take of the calculations (BT1)', () => {
  it('is the interest alone, and no rate at all when idle cash earns nothing', () => {
    const c = { ...CALCULATIONS_DEFAULTS, sigma: 'population', risk_free_pct: 3 } as const;
    expect(interestOf(c)).toEqual({ ...DEFAULT_CALC, risk_free_pct: 3, cash_interest: true });
    expect(interestOf({ ...c, cash_interest: false })).toEqual(DEFAULT_CALC);
  });
});
