import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import { CHART_DEFAULTS, chartDefaultsDoc, type DefaultChart } from '../store/chartDefaults.ts';
import { appDefaults, resetSettingsSync, startSettingsSync } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { INDICATORS, jsonResponse, stubApi } from '../test/render.tsx';
import { useDefaultChartCheck } from './useDefaultChartCheck.ts';

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const ema = { uid: 'ema-1', id: 'ema', params: {}, styles: {}, visible: true };
const gone = { uid: 'gone-2', id: 'gone', params: {}, styles: {}, visible: true };
const dc = (indicators: DefaultChart['indicators']): DefaultChart => ({
  interval: '1D',
  chartType: 'candles',
  lineSource: 'close',
  scaleMode: 'normal',
  indicators,
});

let stop: () => void = () => undefined;

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

afterEach(() => {
  stop();
  vi.unstubAllGlobals();
});

describe('useDefaultChartCheck (DEF4)', () => {
  it('drops quietly what the registry lacks, from app.db’s default chart, not a stale local one', async () => {
    // This browser's old copy; app.db holds a newer default chart, also with an indicator gone.
    useSettingsStore.getState().set({ chart: { ...CHART_DEFAULTS, defaultChart: dc([gone]) } });
    const doc = appDefaults();
    const server = {
      ...doc,
      chart: {
        ...doc.chart,
        ...chartDefaultsDoc({ ...CHART_DEFAULTS, defaultChart: dc([ema, gone]) }),
      },
    };
    const answer: {
      indicators?: (value: PromiseLike<Response>) => void;
      settings?: (value: PromiseLike<Response>) => void;
    } = {};
    stubApi({
      '/api/settings': () =>
        new Promise((resolve) => {
          answer.settings = resolve;
        }),
      '/api/indicators': () =>
        new Promise((resolve) => {
          answer.indicators = resolve;
        }),
    });
    stop = startSettingsSync();
    renderHook(useDefaultChartCheck, { wrapper });
    await waitFor(() => {
      expect(answer.indicators !== undefined && answer.settings !== undefined).toBe(true);
    });
    // The registry answers first; app.db's document only after it.
    answer.indicators?.(jsonResponse(INDICATORS));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(useSettingsStore.getState().chart.defaultChart?.indicators).toEqual([gone]);
    answer.settings?.(jsonResponse({ revision: 3, settings: server }));
    await waitFor(() => {
      expect(useSettingsStore.getState().chart.defaultChart?.indicators).toEqual([ema]);
    });
  });
});
