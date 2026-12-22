import { renderHook } from '@testing-library/react';

import { useChartStore } from './chartStore.ts';
import { recordHistory, useHistoryStore } from './historyStore.ts';
import { useIndicatorStore } from './indicatorStore.ts';
import { useReplayStore } from './replayStore.ts';
import {
  activateChart,
  chartAt,
  DEFAULT_SYNC,
  loadChart,
  sanitizeWorkspace,
  setGrid,
  setSync,
  startWorkspaceSync,
  setChartBackdrop,
  updateChart,
  useChartSetting,
  useWorkspaceStore,
} from './workspaceStore.ts';

let stop: () => void;

beforeEach(() => {
  localStorage.clear();
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useHistoryStore.setState({ past: [], future: [] });
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  stop = startWorkspaceSync();
});

afterEach(() => {
  stop();
});

const symbols = () => useWorkspaceStore.getState().charts.map((c) => c?.chart.symbol ?? null);

describe('sanitizeWorkspace', () => {
  it('falls back to one chart, the defaults and in-range values', () => {
    expect(sanitizeWorkspace('junk')).toEqual({
      grid: '1x1',
      active: 0,
      sync: DEFAULT_SYNC,
      charts: [null, null, null, null],
    });
    // Four charts asked for, only two saved: one chart.
    const saved = sanitizeWorkspace({
      grid: '2x2',
      active: 3,
      sync: { symbol: true, time: 'yes' },
      charts: [{ chart: { symbol: 'MSFT' } }, { chart: { symbol: 'NVDA', interval: '7X' } }],
    });
    expect(saved.grid).toBe('1x1');
    expect(saved.active).toBe(0);
    expect(saved.sync).toEqual({ ...DEFAULT_SYNC, symbol: true });
    expect(saved.charts[1]?.chart).toMatchObject({ symbol: 'NVDA', interval: '1D' });
    expect(sanitizeWorkspace({ grid: '1x2', active: 5, charts: [{}, {}] }).active).toBe(1);
    // The active chart's own settings are the chart store's; any other shown one must be saved.
    expect(sanitizeWorkspace({ grid: '1x2', active: 1, charts: [{}, null] }).grid).toBe('1x2');
    expect(sanitizeWorkspace({ grid: '1x2', active: 1, charts: [null, {}] })).toMatchObject({
      grid: '1x1',
      active: 0,
    });
  });
});

describe('the workspace', () => {
  it('a chart shown for the first time copies symbol, interval and type, not indicators', () => {
    useChartStore.setState({ symbol: 'MSFT', interval: '1W', chartType: 'line', compare: ['SPY'] });
    useIndicatorStore.getState().add('ema', {});
    setGrid('1x2');
    expect(useWorkspaceStore.getState().charts[1]).toEqual({
      chart: expect.objectContaining({
        symbol: 'MSFT',
        interval: '1W',
        chartType: 'line',
        compare: [],
      }) as unknown,
      instances: [],
    });
    expect(useWorkspaceStore.getState().charts[0]?.instances).toHaveLength(1);
    expect(useWorkspaceStore.getState().charts[2]).toBeNull();
  });

  it('activating a chart swaps its settings, indicators and undo history in', () => {
    const stopHistory = recordHistory();
    setGrid('1x2');
    const ema = useIndicatorStore.getState().add('ema', {});
    useChartStore.getState().setSymbol('MSFT');
    const pastOfFirst = useHistoryStore.getState().past;
    expect(pastOfFirst.length).toBeGreaterThan(0);

    activateChart(1);
    expect(useWorkspaceStore.getState().active).toBe(1);
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useIndicatorStore.getState().instances).toEqual([]);
    expect(useHistoryStore.getState().past).toEqual([]);
    // A new indicator's uid never repeats one of another chart.
    expect(useIndicatorStore.getState().add('ema', {})).not.toBe(ema);
    useChartStore.getState().setSymbol('NVDA');

    activateChart(0);
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useIndicatorStore.getState().instances.map((i) => i.uid)).toEqual([ema]);
    expect(useHistoryStore.getState().past).toEqual(pastOfFirst);
    expect(symbols()).toEqual(['MSFT', 'NVDA', null, null]);
    stopHistory();
  });

  it('new indicator uids stay unique across the charts', () => {
    setGrid('1x2');
    const rsi = { uid: 'rsi-9', id: 'rsi', params: {}, styles: {}, visible: true };
    useWorkspaceStore.setState((s) => ({
      charts: s.charts.map((c, i) => (i === 1 && c ? { ...c, instances: [rsi] } : c)),
    }));
    // A layout opened: the active chart's settings are loaded, the others kept.
    const own = chartAt(0);
    if (own === null) throw new Error('chart 1 expected');
    loadChart({ ...own, instances: [] });
    expect(useIndicatorStore.getState().add('ema', {})).toBe('ema-10');
  });

  it('does not activate a hidden chart, nor any during a replay', () => {
    setGrid('2x2');
    setGrid('1x2');
    activateChart(3);
    expect(useWorkspaceStore.getState().active).toBe(0);
    useReplayStore.setState({ mode: 'on' });
    activateChart(1);
    setGrid('1x1');
    expect(useWorkspaceStore.getState()).toMatchObject({ active: 0, grid: '1x2' });
  });

  it('hides charts but keeps them; the active one moves to the first chart', () => {
    setGrid('2x2');
    activateChart(3);
    useChartStore.getState().setSymbol('TSLA');
    setGrid('1x2');
    expect(useWorkspaceStore.getState().active).toBe(0);
    setGrid('2x2');
    expect(symbols()).toEqual(['AAPL', 'AAPL', 'AAPL', 'TSLA']);
  });

  it('patches only a chart that is not the active one', () => {
    setGrid('1x2');
    updateChart(1, { interval: '1h' });
    updateChart(0, { interval: '1W' });
    expect(chartAt(1)?.chart.interval).toBe('1h');
    expect(chartAt(0)?.chart.interval).toBe('1D');
  });

  it('shares the symbol and interval while those syncs are on', () => {
    setGrid('2x2');
    setGrid('1x2'); // charts 3 and 4 are hidden: not synced
    updateChart(1, { compare: ['MSFT', 'SPY'] });
    useChartStore.getState().setSymbol('MSFT');
    expect(symbols()).toEqual(['MSFT', 'AAPL', 'AAPL', 'AAPL']);

    setSync('symbol', true); // turned on: shared at once
    expect(symbols()).toEqual(['MSFT', 'MSFT', 'AAPL', 'AAPL']);
    // A chart does not compare with its own symbol.
    expect(chartAt(1)?.chart.compare).toEqual(['SPY']);
    useChartStore.getState().setSymbol('NVDA');
    expect(symbols()).toEqual(['NVDA', 'NVDA', 'AAPL', 'AAPL']);

    useChartStore.getState().setInterval('1W');
    expect(chartAt(1)?.chart.interval).toBe('1D');
    setSync('interval', true);
    expect(chartAt(1)?.chart.interval).toBe('1W');

    // Activating another chart shares nothing (its own symbol is loaded, not chosen).
    updateChart(1, { symbol: 'TSLA' });
    activateChart(1);
    expect(symbols()).toEqual(['NVDA', 'TSLA', 'AAPL', 'AAPL']);
  });
});

describe("a chart's own background (ER5)", () => {
  it("a chart without one reads none, not the active chart's", () => {
    setGrid('1x2');
    setChartBackdrop(0, 'dots');
    const { result, rerender } = renderHook(({ slot }) => useChartSetting(slot, 'backdrop'), {
      initialProps: { slot: 1 },
    });
    expect(result.current).toBeNull();
    rerender({ slot: 0 });
    expect(result.current).toBe('dots');
    setChartBackdrop(1, 'grain');
    rerender({ slot: 1 });
    expect(result.current).toBe('grain');
    expect(useChartStore.getState().backdrop).toBe('dots');
  });
});
