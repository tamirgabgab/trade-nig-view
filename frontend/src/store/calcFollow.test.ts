import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { familyFrom, familyParams, resamples, withCalc } from '../api/calc.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import { startBacktestFollow } from './backtestFollow.ts';
import {
  BACKTESTS_DEFAULTS,
  CALCULATIONS_DEFAULTS,
  formCosts,
  storedStartProfile,
} from './calcSettings.ts';
import { QUANT_DEFAULTS } from './quantSettings.ts';
import { useSettingsStore } from './settingsStore.ts';
import { sanitizeStrategyState, useStrategyStore } from './strategyStore.ts';

const setBacktests = (patch: object) => {
  const b = useSettingsStore.getState().backtests;
  useSettingsStore.getState().set({ backtests: { ...b, ...patch } });
};

let stop = () => {};
beforeEach(() => {
  useSettingsStore.setState({
    backtests: BACKTESTS_DEFAULTS,
    calculations: CALCULATIONS_DEFAULTS,
    quant: QUANT_DEFAULTS,
  });
  useStrategyStore.setState(useStrategyStore.getInitialState());
  stop = startBacktestFollow();
});
afterEach(() => {
  stop();
  localStorage.clear();
});

describe('the Strategy form follows Settings › Backtests (DEF6)', () => {
  it('opens with the app’s costs: today’s', () => {
    expect(useStrategyStore.getState().settings).toEqual(DEFAULT_COSTS);
  });

  it('follows a change until a cost is typed, then keeps what was typed', () => {
    setBacktests({ capital: 50_000, slippage_bps: 3, cost_pct: 0.1 });
    const s = useStrategyStore.getState().settings;
    expect([s.capital, s.slippage_bps]).toEqual([50_000, 3]);
    // The commission follows the chart's symbol too: the tab sets it (a coin's or a stock's).
    expect(s.cost_pct).toBe(DEFAULT_COSTS.cost_pct);
    useStrategyStore.getState().setSettings({ ...s, capital: 7_000 });
    setBacktests({ capital: 60_000 });
    expect(useStrategyStore.getState().settings.capital).toBe(7_000);
  });

  it('Reset follows Settings again, a coin with its own commission', () => {
    useStrategyStore.getState().setSettings({ ...DEFAULT_COSTS, capital: 7_000 });
    setBacktests({ capital: 80_000, crypto_cost_pct: 0.3 });
    useStrategyStore
      .getState()
      .followSettings(formCosts(useSettingsStore.getState().backtests, true));
    const s = useStrategyStore.getState();
    expect([s.settings.capital, s.settings.cost_pct, s.settingsTyped]).toEqual([
      80_000,
      0.3,
      false,
    ]);
  });

  it('a draft kept from before DEF6 counts as typed only when a cost was changed', () => {
    const typed = (kept: object) =>
      sanitizeStrategyState(kept, useStrategyStore.getInitialState()).settingsTyped;
    expect(typed({ settings: { ...DEFAULT_COSTS, capital: 5_000 } })).toBe(true);
    expect(typed({ settings: { ...DEFAULT_COSTS, borrow_pct: 1 } })).toBe(true);
    expect(typed({ settings: { ...DEFAULT_COSTS, cost_pct: 0.1 }, costTyped: true })).toBe(true);
    // Never edited (a coin's commission followed the symbol): it follows Settings.
    expect(typed({ settings: DEFAULT_COSTS })).toBe(false);
    expect(typed({ settings: { ...DEFAULT_COSTS, cost_pct: 0.25 } })).toBe(false);
    expect(typed({})).toBe(false);
  });

  it('opens on the start-up profile unless a strategy is open; Last keeps the last', () => {
    const initial = useStrategyStore.getInitialState();
    const keep = (profile: string) => {
      localStorage.setItem(
        'chartlab.settings',
        JSON.stringify({ state: { backtests: { profile } }, version: 1 }),
      );
    };
    keep('swing');
    expect(storedStartProfile()).toBe('swing');
    expect(sanitizeStrategyState({ profile: 'day' }, initial).profile).toBe('swing');
    keep('last');
    expect(sanitizeStrategyState({ profile: 'day' }, initial).profile).toBe('day');
    localStorage.clear();
    expect(storedStartProfile()).toBe('position');
  });
});

describe('a run takes Settings › Calculations when Run is clicked (DEF6)', () => {
  it('sends nothing new without the interest, so a run’s key reads as before', () => {
    const c = useSettingsStore.getState().calculations;
    expect(withCalc(DEFAULT_COSTS)).toHaveProperty('calc.cash_interest', true); // BT1's default
    useSettingsStore.getState().set({
      calculations: { ...c, risk_free_pct: 0, cash_interest: false },
    });
    expect(withCalc(DEFAULT_COSTS)).toBe(DEFAULT_COSTS);
    expect(resamples()).toEqual({});
  });

  it('sends what differs, once: a later change does not move the run asked', () => {
    const c = useSettingsStore.getState().calculations;
    useSettingsStore.getState().set({
      calculations: { ...c, risk_free_pct: 4, seed: 7 },
    });
    const asked = withCalc(DEFAULT_COSTS);
    expect(asked).toEqual({
      ...DEFAULT_COSTS,
      calc: { annualisation: 'measured', risk_free_pct: 4, sigma: 'sample', cash_interest: true },
    });
    expect(resamples()).toEqual({ seed: 7 });
    useSettingsStore.getState().set({ calculations: CALCULATIONS_DEFAULTS });
    expect(asked).toHaveProperty('calc.risk_free_pct', 4);
  });
});

describe('a run takes the tests on a family from Settings (QB3)', () => {
  it('sends no family at the defaults, only what differs, in the backend order', () => {
    expect(familyParams()).toEqual({});
    const { quant, calculations } = useSettingsStore.getState();
    useSettingsStore.getState().set({
      quant: { ...quant, fdr_method: 'by', family_block_days: 5 },
      calculations: { ...calculations, seed: 7 },
    });
    expect(familyParams()).toEqual({ family: { method: 'by', block_days: 5, seed: 7 } });
    expect(Object.keys(familyFrom(QUANT_DEFAULTS, CALCULATIONS_DEFAULTS))).toEqual([
      'q',
      'method',
      'alpha',
      'block_days',
      'draws',
      'seed',
    ]);
  });
});
