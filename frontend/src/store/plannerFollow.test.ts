import { beforeEach, describe, expect, it } from 'vitest';

import openapi from '../api/openapi.json?raw';
import { applyScenario, captureScenario, plannerSnapshot } from '../planner/scenarioState.ts';
import { toSimulation } from '../planner/simulation.ts';
import { FORM_FIELDS, GROUPS, WITHDRAW_FIELDS, resetFrom, savedFrom } from './plannerFollow.ts';
import {
  FUND_RANGES,
  INFLATION_MODES,
  PLANNER_DEFAULTS,
  PLANNER_RANGES,
  PROVIDENTS,
  sanitizePlanner,
  type PlannerSettings,
} from './plannerSettings.ts';
import { DEFAULT_FORM, DEFAULT_WITHDRAW, readCompare, usePlannerStore } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

interface Property {
  default?: unknown;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  exclusiveMaximum?: number;
  $ref?: string;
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

const MINE: PlannerSettings = {
  ...PLANNER_DEFAULTS,
  worlds: 20,
  retire_worlds: 12,
  seed: 7,
  block_months: 6,
  inflation_mode: 'historical',
  inflation_mean_pct: 3.5,
  gains_tax_pct: 30,
  study_fund: { ceiling: 20_000, management_pct: 0.4, deposit_pct: 1 },
  retirement_age: 65,
  provident: 'annuity',
  early_study_tax_pct: 35,
};
const settle = (planner: PlannerSettings) => {
  useSettingsStore.getState().set({ planner });
};
const state = () => usePlannerStore.getState();

beforeEach(() => {
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  usePlannerStore.setState(usePlannerStore.getInitialState());
});

/** The backend's model is the one source; this copy must say the same (DEF8, ADR 0138). */
describe('Settings › Planner says what the backend says', () => {
  it('every default, range and choice', () => {
    for (const [field, value] of Object.entries(PLANNER_DEFAULTS)) {
      expect(property('Planner', field).default, field).toEqual(value);
    }
    for (const [field, [lo, hi]] of Object.entries(PLANNER_RANGES)) {
      const p = property('Planner', field);
      expect([p.minimum, p.maximum ?? p.exclusiveMaximum], field).toEqual([lo, hi]);
    }
    for (const [field, [lo, hi]] of Object.entries(FUND_RANGES)) {
      const p = property('FundTerms', field);
      expect([p.minimum, p.maximum], field).toEqual([lo, hi]);
    }
    expect(property('Planner', 'inflation_mode').enum).toEqual([...INFLATION_MODES]);
    expect(property('Planner', 'provident').enum).toEqual([...PROVIDENTS]);
  });

  it('keeps only what the backend takes, whole numbers whole', () => {
    expect(sanitizePlanner(undefined)).toEqual(PLANNER_DEFAULTS);
    expect(sanitizePlanner(MINE)).toEqual(MINE);
    const bad = sanitizePlanner({
      worlds: 12.5,
      seed: -1,
      block_months: 121,
      inflation_persistence: 1,
      early_study_tax_pct: 100,
      inflation_mode: 'cpi',
      study_fund: { ceiling: -1, management_pct: 0.3 },
    });
    expect(bad).toEqual({
      ...PLANNER_DEFAULTS,
      study_fund: { ...PLANNER_DEFAULTS.study_fund, management_pct: 0.3 },
    });
  });

  it('the forms open with the same values as Settings’ defaults', () => {
    expect(DEFAULT_FORM.taxes.gains).toBe(PLANNER_DEFAULTS.gains_tax_pct);
    expect(DEFAULT_WITHDRAW.many.runs).toBe(PLANNER_DEFAULTS.worlds);
    expect(DEFAULT_WITHDRAW.retire.runs).toBe(PLANNER_DEFAULTS.retire_worlds);
    expect(state().compare.simulation.seed).toBe(PLANNER_DEFAULTS.seed);
  });
});

describe('the forms follow Settings › Planner until a value is typed', () => {
  it('moves every form’s fields that follow it', () => {
    settle(MINE);
    const s = state();
    expect(s.form.taxes.gains).toBe(30);
    expect(s.form.inflation).toMatchObject({ mode: 'historical', mean: 3.5 });
    expect(s.form.vehicles.study).toEqual({
      ceiling: 20_000,
      management: 0.4,
      deposit: 1,
      gains: 30,
    });
    expect(s.other.taxes.gains).toBe(30);
    expect(s.compare.simulation).toMatchObject({ runs: 20, seed: 7, blockMonths: 6 });
    expect(s.withdraw.many).toMatchObject({ runs: 20, seed: 7, block: 6 });
    expect(s.withdraw.retire).toMatchObject({
      runs: 12,
      provident: 'annuity',
      retirementAge: 65,
      early: 35,
    });
    // The request takes the values on screen: a saved plan reruns as it was.
    expect(toSimulation(s.compare.simulation, true)).toMatchObject({
      runs: 20,
      seed: 7,
      block_months: 6,
    });
  });

  it('a typed value stays; the fields not typed go on following', () => {
    state().update({ taxes: { ...DEFAULT_FORM.taxes, gains: 28 } });
    state().setCompare({ simulation: { ...state().compare.simulation, runs: 40 } });
    state().setWithdraw({ many: { ...state().withdraw.many, seed: 3 } });
    settle(MINE);
    const s = state();
    expect([s.form.taxes.gains, s.form.taxes.dividend]).toEqual([28, 25]);
    expect(s.form.inflation.mean).toBe(3.5);
    expect([s.compare.simulation.runs, s.compare.simulation.blockMonths]).toEqual([40, 6]);
    expect([s.withdraw.many.seed, s.withdraw.many.runs]).toEqual([3, 20]);
  });

  it('Reset inputs and the default buttons follow Settings again', () => {
    state().update({ taxes: { ...DEFAULT_FORM.taxes, gains: 28 } });
    settle(MINE);
    state().reset();
    expect(state().form.taxes.gains).toBe(30);
    state().setWithdraw({ many: { ...state().withdraw.many, runs: 99.6 } });
    // Save as my default: Settings takes the form's (rounded) and the form follows it again.
    settle(savedFrom(MINE, state().withdraw, GROUPS.withdraw, WITHDRAW_FIELDS));
    state().refollow('withdraw', GROUPS.withdraw);
    expect(useSettingsStore.getState().planner.worlds).toBe(100);
    expect(state().withdraw.many.runs).toBe(100);
    // Reset to app default: Settings' group back to the app's, and the form with it.
    settle(
      resetFrom(
        useSettingsStore.getState().planner,
        PLANNER_DEFAULTS,
        GROUPS.withdraw,
        WITHDRAW_FIELDS,
      ),
    );
    state().refollow('withdraw', GROUPS.withdraw);
    expect(state().withdraw.many).toMatchObject({ runs: 1000, seed: 1, block: 12 });
    expect(useSettingsStore.getState().planner.retire_worlds).toBe(12); // not of the group
  });

  it('the Market group’s default buttons move the inflation of both options', () => {
    // The option aside has its own inflation, as after "apply as option B".
    usePlannerStore.setState({
      other: { ...state().other, inflation: { ...state().other.inflation, mean: 5 } },
      follows: { ...state().follows, other: [] },
    });
    settle(resetFrom(MINE, PLANNER_DEFAULTS, GROUPS.market, FORM_FIELDS));
    state().refollow('form', GROUPS.market);
    expect(state().form.inflation).toMatchObject({ mode: 'assumed', mean: 2.5 });
    expect(state().other.inflation).toEqual(state().form.inflation);
  });

  it('moves the options aside, C and D, too (TY7)', () => {
    state().setCount(4);
    state().swap('c');
    state().update({ taxes: { ...DEFAULT_FORM.taxes, gains: 28 } });
    state().swap('a');
    settle(MINE);
    const [c, d] = state().parked;
    expect([c.form.taxes.gains, d.form.taxes.gains]).toEqual([28, 30]);
    expect([c.withdraw.many.runs, d.withdraw.many.runs]).toEqual([20, 20]);
  });

  it('a loaded scenario opens with its own values and follows nothing', () => {
    const saved = captureScenario(undefined);
    settle(MINE);
    const undo = plannerSnapshot();
    applyScenario(saved);
    expect(state().form.taxes.gains).toBe(25);
    settle({ ...MINE, gains_tax_pct: 40 });
    expect(state().form.taxes.gains).toBe(25);
    undo();
    expect(state().form.taxes.gains).toBe(40);
  });

  it('a scenario saved before the Withdraw tab had settings keeps what of it follows', () => {
    const older = captureScenario(undefined);
    delete older.withdraw;
    applyScenario(older);
    settle(MINE);
    expect(state().withdraw.many.runs).toBe(20);
    expect(state().form.taxes.gains).toBe(25); // the scenario's own
  });

  it('a form stored before DEF8 follows where it holds the old default', async () => {
    const form = { ...DEFAULT_FORM, taxes: { ...DEFAULT_FORM.taxes, gains: 28 } };
    settle(MINE); // first: the store's write would replace the entry
    localStorage.setItem(
      'chartlab.planner',
      JSON.stringify({ state: { form, withdraw: DEFAULT_WITHDRAW }, version: 2 }),
    );
    await usePlannerStore.persist.rehydrate();
    expect([state().form.taxes.gains, state().form.taxes.dividend]).toEqual([28, 25]);
    expect(state().form.inflation.mean).toBe(3.5);
    expect(state().withdraw.many.runs).toBe(20);
    expect(state().follows.form).not.toContain('taxes.gains');
  });

  it('a version-3 entry keeps what it stored follows', async () => {
    settle(MINE);
    state().setWithdraw({ many: { ...state().withdraw.many, runs: 20 } }); // the same: still follows
    state().update({ taxes: { ...state().form.taxes, dividend: 30 } });
    await usePlannerStore.persist.rehydrate();
    settle({ ...MINE, dividend_tax_pct: 10, worlds: 50 });
    expect(state().form.taxes.dividend).toBe(30);
    expect(state().withdraw.many.runs).toBe(50);
  });

  it('a Compare stored before the seed keeps its own values and takes the default seed', () => {
    const read = readCompare({ discount: 5, simulation: { runs: 300, blockMonths: 24 } });
    expect(read.simulation).toMatchObject({ runs: 300, blockMonths: 24, seed: 1 });
    expect(read.discount).toBe(5);
  });
});
