import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import { useChartStore } from '../store/chartStore.ts';
import { CHART_DEFAULTS } from '../store/chartDefaults.ts';
import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { chartAt, setGrid, updateChart, useWorkspaceStore } from '../store/workspaceStore.ts';
import { stubApi, SYMBOLS } from '../test/render.tsx';
import { useSessionStart } from './useSessionStart.ts';

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

beforeEach(() => {
  localStorage.clear();
  useChartStore.setState(useChartStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  useLayoutStore.setState({ status: 'saved' });
  stubApi({ '/api/symbols': { body: SYMBOLS } });
});

afterEach(() => {
  vi.unstubAllGlobals();
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

const [first, second] = SYMBOLS;

describe('useSessionStart (DEF3)', () => {
  it('Restore off: one chart on the start-up symbol and interval', async () => {
    useSettingsStore.setState({
      general: {
        ...GENERAL_DEFAULTS,
        restoreSession: false,
        startSymbol: second?.symbol ?? '',
        startInterval: '1h',
      },
    });
    useChartStore.getState().setSymbol(first?.symbol ?? '');
    setGrid('2x1');
    renderHook(useSessionStart, { wrapper });
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe(second?.symbol);
    });
    expect(useChartStore.getState().interval).toBe('1h');
    expect(useWorkspaceStore.getState().grid).toBe('1x1');
  });

  it('Restore on: a symbol that no longer exists gives way to the start-up symbol, with a toast', async () => {
    useSettingsStore.setState({
      general: { ...GENERAL_DEFAULTS, startSymbol: first?.symbol ?? '' },
    });
    useChartStore.getState().setSymbol('GONE');
    renderHook(useSessionStart, { wrapper });
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe(first?.symbol);
    });
    expect(useUiStore.getState().toast?.message).toBe(
      `GONE is no longer available: showing ${first?.display ?? ''}`,
    );
  });

  it('Restore on: every shown chart is checked, the hidden ones too', async () => {
    useSettingsStore.setState({
      general: { ...GENERAL_DEFAULTS, startSymbol: first?.symbol ?? '' },
    });
    setGrid('2x1');
    updateChart(1, { symbol: 'GONE' });
    renderHook(useSessionStart, { wrapper });
    await waitFor(() => {
      expect(chartAt(1)?.chart.symbol).toBe(first?.symbol);
    });
    expect(useChartStore.getState().symbol).toBe('AAPL');
    expect(useUiStore.getState().toast?.message).toMatch(/^GONE is no longer available/);
  });

  it('Restore off with a default chart: it opens on the start-up symbol and interval (DEF4)', async () => {
    useSettingsStore.setState({
      general: {
        ...GENERAL_DEFAULTS,
        restoreSession: false,
        startSymbol: second?.symbol ?? '',
        startInterval: '1h',
      },
      chart: {
        ...CHART_DEFAULTS,
        defaultChart: {
          interval: '1W',
          chartType: 'line',
          lineSource: 'close',
          scaleMode: 'log',
          indicators: [{ uid: 'rsi-1', id: 'rsi', params: {}, styles: {}, visible: true }],
        },
      },
    });
    useChartStore.getState().setSymbol(first?.symbol ?? '');
    useIndicatorStore.getState().add('ema', {});
    renderHook(useSessionStart, { wrapper });
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe(second?.symbol);
    });
    expect(useChartStore.getState()).toMatchObject({
      interval: '1h',
      chartType: 'line',
      scaleMode: 'log',
    });
    expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['rsi']);
  });
});
