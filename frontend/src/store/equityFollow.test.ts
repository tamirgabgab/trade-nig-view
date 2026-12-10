import { beforeEach, describe, expect, it } from 'vitest';

import { sanitizeSweep } from '../api/equitySweep.ts';
import { firstPanel, useChartStore } from './chartStore.ts';
import {
  PANEL_FIELDS,
  PANEL_PATHS,
  PLAN_FIELDS,
  PLAN_PATHS,
  planSavePaths,
  toForm,
  toSettings,
  writeEquity,
} from './equityFollow.ts';
import { EQUITY_SETTINGS_DEFAULTS, type EquitySettings } from './equitySettings.ts';
import {
  EQUITY_DEFAULTS,
  SALARY_MAX,
  equitySnapshot,
  readEquityState,
  useEquityStore,
} from './equityStore.ts';
import { equityOf, usePlannerStore } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

const YEAR = new Date().getFullYear();
const D = EQUITY_SETTINGS_DEFAULTS;
const MINE: EquitySettings = {
  ...D,
  points: 3,
  start_years_back: 2,
  start_month: 7,
  espp: { ...D.espp, contribution_pct: 10, sale: 'quick' },
  rsu: { ...D.rsu, grants: 3 },
  worlds: { ...D.worlds, runs: 300, seed: 7, block_months: 6 },
  assumed_cpi_pct: 3,
  add_to_market: true,
  compare: { ...D.compare, discount_pct: 10, marginal_rate_pct: 35 },
  sweep: { ...D.sweep, months_back: 36, step: 10 },
};
const settle = (equity: EquitySettings) => {
  useSettingsStore.getState().set({ equity });
};
const state = () => useEquityStore.getState();

beforeEach(() => {
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useEquityStore.setState(useEquityStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  usePlannerStore.setState(usePlannerStore.getInitialState());
});

describe('the Equity tab follows Settings › Equity until a value is typed', () => {
  it('moves every followed field, in the form’s units', () => {
    settle(MINE);
    const s = state();
    expect(s.points).toBe(3);
    expect(s.esppPlan).toMatchObject({ startYear: YEAR - 2, startMonth: 7, contributionPct: 10 });
    expect(s.esppPlan.sale).toBe('quick');
    expect(s.rsuPlan).toMatchObject({ startYear: YEAR - 2, grants: 3 });
    expect(s.worlds).toMatchObject({ runs: 300, seed: 7, blockMonths: 6 });
    // Not settings: the plan's own, and the dollar source stays as it was (not an edit).
    expect([s.salary, s.espp, s.worlds.savings, s.fxSource]).toEqual([0, null, 0, 'settings']);
  });

  it('a typed field keeps its value; the others go on following', () => {
    state().updateEspp({ contributionPct: 12 });
    state().updateWorlds({ runs: 2000 });
    settle(MINE);
    expect(state().esppPlan.contributionPct).toBe(12);
    expect(state().worlds.runs).toBe(2000);
    expect(state().worlds.seed).toBe(7);
    expect(state().follows).not.toContain('esppPlan.contributionPct');
  });

  it('Reset inputs puts every field on Settings, keeps the stocks; Undo puts them back', () => {
    state().setStock('espp', 'INTC');
    state().update({ salary: 30_000, points: 4 });
    state().updateRsu({ grants: 9 });
    settle(MINE);
    const undo = equitySnapshot();
    state().reset();
    expect(state()).toMatchObject({ espp: 'INTC', salary: 0, points: 3, follows: PLAN_PATHS });
    expect(state().rsuPlan.grants).toBe(3);
    undo();
    expect(state()).toMatchObject({ espp: 'INTC', salary: 30_000, points: 4 });
    expect(state().rsuPlan.grants).toBe(9);
  });

  it('a plan stored before DEF9 follows with its fields at the app’s default', () => {
    const stored = {
      ...EQUITY_DEFAULTS,
      salary: 20_000,
      esppPlan: { ...EQUITY_DEFAULTS.esppPlan, discountPct: 10 },
    };
    const read = readEquityState(stored);
    expect(read.follows).toContain('esppPlan.contributionPct');
    expect(read.follows).not.toContain('esppPlan.discountPct');
    expect(readEquityState(undefined).follows).toEqual(PLAN_PATHS);
  });

  it('a stored plan’s start is its own: it does not move a year every January (review)', () => {
    const read = readEquityState({ ...EQUITY_DEFAULTS, follows: PLAN_PATHS });
    for (const path of ['esppPlan.startYear', 'esppPlan.startMonth', 'rsuPlan.startYear'])
      expect(read.follows).not.toContain(path);
    expect(read.follows).toContain('esppPlan.contributionPct');
  });

  it('a salary stored above the maximum is kept at it', () => {
    expect(readEquityState({ salary: 5_000_000 }).salary).toBe(SALARY_MAX);
    expect(readEquityState({ salary: -1 }).salary).toBe(0);
  });
});

describe('Save as my default and Reset to app default', () => {
  it('the plan saves its fields, whole numbers rounded, ESPP’s start', () => {
    const form = {
      ...EQUITY_DEFAULTS,
      points: 3.5,
      esppPlan: { ...EQUITY_DEFAULTS.esppPlan, startYear: YEAR - 3, holdYears: 4.4 },
      rsuPlan: { ...EQUITY_DEFAULTS.rsuPlan, startYear: YEAR - 7 },
      worlds: { ...EQUITY_DEFAULTS.worlds, runs: 512.6 },
    };
    const { settings, refused } = writeEquity(D, form, PLAN_PATHS, PLAN_FIELDS, YEAR);
    expect(refused).toEqual([]);
    expect(settings).toMatchObject({ points: 3.5, start_years_back: 3 });
    expect(settings.espp.hold_years).toBe(4);
    expect(settings.worlds.runs).toBe(513);
  });

  it('the plan saves one start: a typed RSU start stays its own (review of DEF9)', () => {
    const rsuOnly = {
      ...EQUITY_DEFAULTS,
      espp: null,
      rsu: 'AAPL',
      rsuPlan: { ...EQUITY_DEFAULTS.rsuPlan, startYear: YEAR - 7 },
    };
    const only = writeEquity(D, rsuOnly, planSavePaths(rsuOnly), PLAN_FIELDS, YEAR);
    expect(only.settings.start_years_back).toBe(7);
    const both = { ...rsuOnly, espp: 'AAPL' };
    const saved = writeEquity(D, both, planSavePaths(both), PLAN_FIELDS, YEAR);
    expect(saved.settings.start_years_back).toBe(5);
    // Not taken, so the button does not make it follow the ESPP's start.
    expect(saved.taken).not.toContain('rsuPlan.startYear');
  });

  it('a value Settings does not take is not saved, the others are', () => {
    const form = {
      ...EQUITY_DEFAULTS,
      points: 3,
      worlds: { ...EQUITY_DEFAULTS.worlds, seed: 2 ** 40 },
    };
    const { settings, refused } = writeEquity(MINE, form, PLAN_PATHS, PLAN_FIELDS, YEAR);
    expect(refused).toEqual(['worlds.seed']);
    expect(settings.worlds.seed).toBe(MINE.worlds.seed);
    expect(settings.points).toBe(3);
  });

  it('Reset to app default puts the app’s values back', () => {
    const { settings } = writeEquity(MINE, state(), PLAN_PATHS, PLAN_FIELDS, YEAR, true);
    // Only the plan's fields: the CPI, the Market's and the panel's are not the tab's.
    const { assumed_cpi_pct, add_to_market, compare, sweep } = MINE;
    expect(settings).toEqual({ ...D, assumed_cpi_pct, add_to_market, compare, sweep });
  });

  it('the panel saves its rates as % and the step of a date axis only', () => {
    const panel = { ...firstPanel(), capital_rate: 0.29, marginal_rate: 0.5 };
    const saved = writeEquity(D, panel, PANEL_PATHS, PANEL_FIELDS, YEAR).settings;
    expect([saved.compare.capital_rate_pct, saved.compare.marginal_rate_pct]).toEqual([29, 50]);
    const holding = {
      ...panel,
      sweep: { ...panel.sweep, x: { ...panel.sweep.x, param: 'holding' as const, step: 2 } },
    };
    const out = writeEquity(D, holding, PANEL_PATHS, PANEL_FIELDS, YEAR);
    expect(out.settings.sweep.step).toBe(D.sweep.step);
    expect(out.taken).not.toContain('sweep.x.step');
  });

  it('the units go there and back', () => {
    expect(toSettings('start_years_back', toForm('start_years_back', 4, YEAR), YEAR)).toBe(4);
    for (const pct of [0, 25, 29, 47, 99]) {
      const key = 'compare.capital_rate_pct';
      expect(toSettings(key, toForm(key, pct, YEAR), YEAR)).toBe(pct);
    }
  });
});

describe('the chart’s Equity compare panel', () => {
  it('opens the first time with Settings’ values, then keeps its own', () => {
    settle(MINE);
    useChartStore.getState().setEquityCompare({ time: 1_700_000_000 });
    const s = useChartStore.getState().equityCompare;
    expect(s).toMatchObject({ discount: 10, marginal_rate: 0.35, time: 1_700_000_000 });
    expect(s?.sweep).toMatchObject({ months_back: 36, x: { param: 't0', step: 10 } });
    settle(D);
    expect(useChartStore.getState().equityCompare?.discount).toBe(10);
  });

  it('a panel stored before DEF9 keeps the app’s 60 months', () => {
    settle(MINE);
    expect(sanitizeSweep({ holding_months: 12 }).months_back).toBe(60);
  });
});

describe('the Market plan and Settings › Equity', () => {
  it('a new plan adds the Equity sales when Settings says so', () => {
    settle(MINE);
    expect(usePlannerStore.getState().form.equity).toBe(false);
    usePlannerStore.getState().reset();
    expect(usePlannerStore.getState().form.equity).toBe(true);
  });

  it('sends Settings’ CPI and the Market plan’s own dollar source with the Equity deposits', () => {
    settle(MINE);
    state().setStock('espp', 'INTC');
    state().update({ salary: 30_000 });
    useEquityStore.setState({ fxSource: 'yahoo' });
    const form = { ...usePlannerStore.getState().form, equity: true, fxSource: 'boi' as const };
    expect(equityOf(form)).toMatchObject({ assumed_cpi_pct: 3, fx_source: 'boi' });
    // A plan saved before DEF5 (no source) keeps the Equity tab's.
    expect(equityOf({ ...form, fxSource: null })).toMatchObject({ fx_source: 'yahoo' });
  });
});
