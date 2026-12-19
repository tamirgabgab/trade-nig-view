import { beforeEach, describe, expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { RulesStrategy } from '../api/strategies.ts';
import { fromStrategy, toStrategy } from '../components/ruleDraft.ts';
import { sanitizeStrategyState, unsaved, useStrategyStore } from './strategyStore.ts';
import { useUiStore } from './uiStore.ts';

const RULES: RulesStrategy = {
  kind: 'rules',
  profile: 'position',
  description: '',
  long: { entry: [], exit: [] },
  short: { entry: [], exit: [] },
  exits: [],
} as unknown as RulesStrategy;

const initial = () => useStrategyStore.getInitialState();
const isUnsaved = () => {
  const c = useStrategyStore.getState().current;
  return c !== null && unsaved(c);
};

describe('the Strategy tab kept across a reload (UX8)', () => {
  beforeEach(() => {
    useStrategyStore.setState(initial());
    useUiStore.setState(useUiStore.getInitialState());
  });

  it('a strategy chosen from somewhere keeps its saved version; edits make it unsaved', () => {
    const { choose, edit } = useStrategyStore.getState();
    choose({ source: 'example', name: 'Example: x', revision: 0, strategy: RULES });
    const c = useStrategyStore.getState().current;
    expect(c !== null && unsaved(c)).toBe(false);
    edit({ ...RULES, description: 'changed' });
    const d = useStrategyStore.getState().current;
    expect(d !== null && unsaved(d)).toBe(true);
    choose({ source: 'new', name: 'rules', revision: 0, strategy: RULES });
    const n = useStrategyStore.getState().current;
    expect(n !== null && unsaved(n)).toBe(true); // saved nowhere
  });

  it('the same rules built another way are not unsaved: as the editor writes them, any key order', () => {
    const cond = { left: { price: 'close', ago: 0 }, op: '>', right: { value: 1, ago: 0 } };
    const saved = { ...RULES, long: { entry: [[cond]], exit: [] } } as unknown as RulesStrategy;
    const { choose, edit } = useStrategyStore.getState();
    choose({ source: 'saved', name: 'Mine', revision: 1, strategy: saved });
    const d = fromStrategy(saved);
    edit(toStrategy(saved, d.long, d.short, d.filters)); // what the editor writes back
    expect(isUnsaved()).toBe(false);
    const reordered = Object.fromEntries(Object.entries(saved).reverse()) as RulesStrategy;
    edit(reordered);
    expect(isUnsaved()).toBe(false);
    edit({ ...saved, max_trades: 3 });
    expect(isUnsaved()).toBe(true);
  });

  it('keeps what has the right shape, and the run shares the current strategy', () => {
    const current = { source: 'new', name: 'rules', revision: 0, strategy: RULES, pristine: null };
    const query = {
      symbol: 'AAPL',
      interval: null,
      strategy: JSON.parse(JSON.stringify(RULES)) as RulesStrategy,
      settings: DEFAULT_COSTS,
      start: null,
      until: null,
    };
    const state = sanitizeStrategyState(
      {
        profile: 'position',
        current,
        settings: { ...DEFAULT_COSTS, capital: 5000 },
        run: { query, split: null },
        resultsOpen: true,
        resultsTab: 'trades',
        open: { leaderboard: true, build: 'yes' },
      },
      initial(),
    );
    expect(state.current?.strategy).toEqual(RULES);
    expect(state.run?.query.strategy).toBe(state.current?.strategy); // the tab compares them
    expect(state.settings.capital).toBe(5000);
    expect(state.resultsOpen).toBe(true);
    expect(state.resultsTab).toBe('trades');
    expect(state.open).toMatchObject({
      build: true,
      backtest: true,
      leaderboard: true,
      ideas: false,
    });
  });

  it('drops what does not fit: a broken strategy, a replay cut, an evaluation tab, another profile', () => {
    const bad = sanitizeStrategyState(
      {
        profile: 'nope',
        current: { name: 'x', strategy: { kind: 'other' } },
        run: { query: { strategy: RULES, cursor: 5 } },
        resultsOpen: true,
        resultsTab: 'sweep',
      },
      initial(),
    );
    expect(bad.profile).toBe('position');
    expect(bad.current).toBeNull();
    expect(bad.run).toBeNull();
    expect(bad.resultsOpen).toBe(false);
    expect(bad.resultsTab).toBe('overview');
    const other = sanitizeStrategyState(
      { profile: 'day', current: { source: 'new', name: 'r', revision: 0, strategy: RULES } },
      initial(),
    );
    expect(other.current).toBeNull(); // a Position strategy under Day: not the tab's
    expect(sanitizeStrategyState(null, initial())).toMatchObject({ current: null, run: null });
    const current = { source: 'saved', name: 'x', revision: 1, strategy: RULES };
    for (const broken of [
      { ...current, source: 'elsewhere' },
      { ...current, revision: 'x' },
      { ...current, pristine: {} },
      { ...current, range: { start: 5, until: null } },
    ]) {
      expect(sanitizeStrategyState({ current: broken }, initial()).current).toBeNull();
    }
    const costs = sanitizeStrategyState(
      { settings: { capital: '5000', spread: 'wide', cost_pct: 0.2, extra: 1 } },
      initial(),
    ).settings;
    expect(costs).toEqual({ ...DEFAULT_COSTS, cost_pct: 0.2 }); // only the well-typed cost
  });

  it('a saved run of the strategy on screen shares its object, as after a reload (XY2)', () => {
    const { choose, showRun } = useStrategyStore.getState();
    choose({ source: 'example', name: 'Example: x', revision: 0, strategy: RULES });
    const query = {
      symbol: 'AAPL',
      interval: null,
      strategy: structuredClone(RULES), // read back from JSON: a new object
      settings: DEFAULT_COSTS,
      start: null,
      until: null,
    };
    showRun({ query, split: null, saved: 1 });
    expect(useStrategyStore.getState().run?.query.strategy).toBe(RULES);
    showRun({ query: { ...query, strategy: { ...RULES, description: 'other' } }, split: null });
    expect(useStrategyStore.getState().run?.query.strategy).not.toBe(RULES);
  });

  it('says a draft was restored, and Discard goes back to the saved version', async () => {
    const saved = { ...RULES, description: 'saved' };
    localStorage.setItem(
      'chartlab.strategy',
      JSON.stringify({
        state: {
          profile: 'position',
          current: { source: 'saved', name: 'Mine', revision: 2, strategy: RULES, pristine: saved },
        },
        version: 1,
      }),
    );
    await useStrategyStore.persist.rehydrate();
    const toast = useUiStore.getState().toast;
    expect(toast?.message).toBe('Draft restored');
    expect(toast?.action?.label).toBe('Discard');
    useStrategyStore
      .getState()
      .choose({ source: 'example', name: 'Mine', revision: 0, strategy: RULES });
    useStrategyStore.getState().edit({ ...RULES, description: 'new work' });
    toast?.action?.run(); // another strategy by the same name: left alone
    expect(useStrategyStore.getState().current?.strategy.description).toBe('new work');
    useStrategyStore
      .getState()
      .choose({ source: 'saved', name: 'Mine', revision: 2, strategy: saved });
    useStrategyStore.getState().edit(RULES);
    toast?.action?.run();
    expect(useStrategyStore.getState().current?.strategy).toEqual(saved);
    localStorage.removeItem('chartlab.strategy');
  });

  it('the side panel keeps its tab and whether it is docked open', async () => {
    localStorage.setItem(
      'chartlab.ui',
      JSON.stringify({ state: { sidebarTab: 'strategy', docked: false }, version: 1 }),
    );
    await useUiStore.persist.rehydrate();
    expect(useUiStore.getState().sidebarTab).toBe('strategy');
    expect(useUiStore.getState().watchlist.docked).toBe(false);
    localStorage.setItem(
      'chartlab.ui',
      JSON.stringify({ state: { sidebarTab: 'nowhere', docked: 3 }, version: 1 }),
    );
    useUiStore.setState(useUiStore.getInitialState());
    await useUiStore.persist.rehydrate();
    expect(useUiStore.getState().sidebarTab).toBe('watchlist');
    expect(useUiStore.getState().watchlist.docked).toBe(true);
    localStorage.removeItem('chartlab.ui');
  });
});
