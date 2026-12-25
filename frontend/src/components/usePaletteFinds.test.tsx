import { act, waitFor } from '@testing-library/react';

import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { filterCommands, type Command } from './commands.ts';
import { usePaletteFinds } from './usePaletteFinds.ts';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

const at = '2026-12-17T10:00:00+02:00';
const alert = (id: string, title: string, rule: object) => ({
  id,
  symbol: 'AAPL',
  title,
  trigger: 'once',
  active: true,
  fired: 0,
  fired_at: null,
  rule,
});
const SCREEN = {
  name: 'Quiet leaders',
  revision: 1,
  updated_at: at,
  filters: { indicators: [], groups: [] },
  source: { universe: 'trading' },
  result: null,
};
const RUN = {
  id: 7,
  ran_at: at,
  name: null,
  kept: false,
  summary: { symbol: 'TSLA', interval: '1D', strategy: 'Golden cross' },
};
const LAYOUT = { name: 'Morning', revision: 1, updated_at: at, symbol: 'SPY', interval: '1D' };

const seen = vi.fn<(finds: Command[]) => void>();
function Finds() {
  seen(usePaletteFinds());
  return null;
}
const shown = () => seen.mock.lastCall?.[0] ?? [];
const labels = (query: string) =>
  filterCommands(shown(), query).map((c) => `${c.group}: ${c.label}`);
const run = (id: string) => {
  const found = shown().find((c) => c.id === id);
  if (found === undefined) throw new Error(`no ${id}`);
  act(found.run);
};

beforeEach(async () => {
  useUiStore.setState(useUiStore.getInitialState());
  useScreenerDraft.setState(useScreenerDraft.getInitialState());
  useFindStore.setState(useFindStore.getInitialState());
  useWatchlistStore.setState(useWatchlistStore.getInitialState());
  stubApi({
    '/api/symbol-notes': {
      body: { notes: [{ symbol: 'AAPL', note: 'Wait for the earnings', updated_at: at }] },
    },
    '/api/alerts': {
      body: {
        alerts: [
          alert('p1', 'AAPL above 200', { kind: 'price', level: 200, direction: 'cross_up' }),
          alert('w1', 'AAPL oversold', { kind: 'watcher', interval: '1D', filters: {} }),
        ],
        log: [],
        seq: 0,
        polled: [],
      },
    },
    '/api/screens': { body: { screens: [SCREEN] } },
    '/api/backtest/runs': { body: [RUN] },
    '/api/backtest/runs/7': {
      body: {
        ...RUN,
        request: { symbol: 'TSLA' },
        response: { strategy: {}, buy_and_hold: {}, hindsight: {}, decisions: {}, sides: {} },
      },
    },
    '/api/layouts': { body: { layouts: [LAYOUT] } },
    '/api/expressions': {
      body: { expressions: [{ name: 'dip', text: 'rsi(14) < 30', revision: 1 }], names: [] },
    },
  });
  renderWithQuery(<Finds />);
  await waitFor(() => {
    const groups = new Set(shown().map((c) => c.group));
    expect([...groups]).toHaveLength(9);
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('what Ctrl+K finds (WV3)', () => {
  it('finds what it found nothing for', () => {
    expect(labels('commission')).toContain('Settings: Commission');
    expect(labels('my rules')[0]).toBe('Tabs: Portfolio › Decisions › My rules');
    expect(labels('capital gains')[0]).toBe('Tabs: Portfolio › Income & tax › Tax by year');
    expect(labels('rebalanc')[0]).toBe('Tabs: Portfolio › Allocation › Rebalancing plan');
    expect(labels('aapl note')).toEqual(['Notes: AAPL: Wait for the earnings']);
  });

  it('finds the saved things, and only the watchers of the alerts', () => {
    expect(labels('oversold')).toEqual(['Watchers: AAPL oversold']);
    expect(labels('above 200')).toEqual([]);
    expect(labels('leaders')).toEqual(['Saved screens: Quiet leaders']);
    expect(labels('golden cross')).toContain('Saved runs: Golden cross · TSLA 1D');
    expect(labels('morning')).toEqual(['Layouts: Morning']);
    expect(labels('dip')).toEqual(['Saved expressions: $dip: rsi(14) < 30']);
  });

  it('gives each its own id', () => {
    const ids = shown().map((c) => c.id);
    expect(ids.filter((id, i) => ids.indexOf(id) !== i)).toEqual([]);
  });

  it('opens each where it is', async () => {
    run('Settings-tax');
    expect(useUiStore.getState()).toMatchObject({ modal: 'settings', settingsSection: 'tax' });
    run('Tabs-planner/withdraw');
    expect(useUiStore.getState()).toMatchObject({
      view: 'planner',
      pageTabs: { planner: 'withdraw' },
    });
    run('Watchers-w1');
    expect(useUiStore.getState()).toMatchObject({
      view: 'chart',
      sidebarTab: 'alerts',
      rowGo: { place: 'watcher', id: 'w1' },
    });
    run('Saved screens-Quiet leaders');
    expect(useUiStore.getState().view).toBe('screener');
    expect(useScreenerDraft.getState().loaded?.name).toBe('Quiet leaders');
    run('Watchlists-Default');
    expect(useUiStore.getState()).toMatchObject({ view: 'chart', sidebarTab: 'watchlist' });
    expect(useWatchlistStore.getState().active).toBe('Default');
    run('Saved expressions-dip');
    expect(useFindStore.getState()).toMatchObject({ open: true, text: '$dip', watcher: false });
    run('Notes-AAPL');
    expect(useUiStore.getState()).toMatchObject({ modal: 'symbolNote', symbolSeed: 'AAPL' });
    run('Saved runs-7');
    await waitFor(() => {
      expect(useStrategyStore.getState().run?.saved).toBe(7);
    });
    expect(useUiStore.getState().sidebarTab).toBe('strategy');
  });
});
