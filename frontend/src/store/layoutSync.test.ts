import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { jsonResponse, stubApi } from '../test/render.tsx';
import { useChartStore } from './chartStore.ts';
import { useHistoryStore } from './historyStore.ts';
import { useIndicatorStore } from './indicatorStore.ts';
import { useLayoutStore } from './layoutStore.ts';
import { useUiStore } from './uiStore.ts';
import { DEFAULT_SYNC, useWorkspaceStore } from './workspaceStore.ts';
import { waitFor } from '@testing-library/react';

import {
  applyLayout,
  currentLayout,
  markRead,
  saveAs,
  saveLayoutNow,
  saveNow,
  scheduleSave,
  startLayoutSync,
} from './layoutSync.ts';

let puts: { name: string; body: Record<string, unknown> }[];

const indicator = (uid: string, id: string) => ({
  uid,
  id,
  params: { length: 20 },
  styles: {},
  visible: true,
  pane_stretch: null,
});
const EMA = { ...indicator('ema-7', 'ema'), interval: '1M' }; // LP8

function backend(revisions: Record<string, number>, indicators: object[] = [EMA]) {
  puts = [];
  stubApi({
    '/api/layouts/Unnamed': (_url, init) => route('Unnamed', init),
    '/api/layouts/Swing': (_url, init) => route('Swing', init),
  });
  function route(name: string, init: RequestInit | undefined) {
    if (init?.method === 'PUT') {
      const body = JSON.parse(init.body as string) as Record<string, unknown>;
      puts.push({ name, body });
      const current = revisions[name] ?? 0;
      if (body['revision'] !== current) {
        return jsonResponse({ title: 'Conflict', status: 409, code: 'revision_conflict' }, 409);
      }
      revisions[name] = current + 1;
      return jsonResponse({
        ...body,
        name,
        revision: current + 1,
        schema_version: 2,
        updated_at: '',
      });
    }
    return revisions[name] === undefined
      ? jsonResponse({ title: 'Not found', status: 404, code: 'layout_not_found' }, 404)
      : jsonResponse({
          name,
          revision: revisions[name],
          schema_version: 2,
          grid: '1x1',
          active: 0,
          charts: [
            {
              symbol: 'NVDA',
              interval: '1W',
              chart_type: 'line',
              scale_mode: 'log',
              auto_scale: true,
              adjusted: true,
              indicators,
              visible_range: { from: '2026-01-05', to: '2026-11-16' },
            },
          ],
        });
  }
}

beforeEach(() => {
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useLayoutStore.setState({ name: 'Unnamed', revision: 0, status: 'saved', pending: {} });
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.removeItem('chartlab.phone');
});

const LAST_YEAR = { start: '2025-01-01', end: '2025-12-31', over: '2026-01-01' };

describe('layout sync', () => {
  it('loads the open layout, saves the chart, and after a save elsewhere (409) saves on top', async () => {
    const revisions = { Unnamed: 3 };
    backend(revisions);
    const stop = startLayoutSync();
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('NVDA'); // the stored layout
    });
    revisions.Unnamed = 5; // another window saved meanwhile
    useChartStore.getState().setSymbol('TSLA');
    await saveNow();
    stop();
    expect(puts.map((p) => p.body['revision'])).toEqual([3, 5]);
    expect(puts[1]?.body).toMatchObject({
      grid: '1x1',
      charts: [{ symbol: 'TSLA', chart_type: 'line' }],
    });
    expect(useLayoutStore.getState()).toMatchObject({ revision: 6, status: 'saved' });
  });

  it('LP8: reads an indicator’s interval from the layout and saves it back', async () => {
    backend({ Unnamed: 3 });
    const stop = startLayoutSync();
    await waitFor(() => {
      expect(useIndicatorStore.getState().instances[0]?.interval).toBe('1M');
    });
    useChartStore.getState().setSymbol('TSLA');
    await saveNow();
    stop();
    const charts = puts[0]?.body['charts'] as { indicators: Record<string, unknown>[] }[];
    expect(charts[0]?.indicators[0]).toMatchObject({ uid: 'ema-7', interval: '1M' });
  });

  it('keeps a change made before the stored layout arrived, and saves it on top', async () => {
    const revisions = { Unnamed: 3 };
    backend(revisions);
    useChartStore.setState({ compare: ['SPY', 'MSFT'] });
    const stop = startLayoutSync();
    // Removed right after the reload, while the stored layout (NVDA, no compares) is on its way.
    useChartStore.getState().removeCompare('MSFT');
    await waitFor(() => {
      expect(useLayoutStore.getState().revision).toBe(3);
    });
    expect(useChartStore.getState()).toMatchObject({ symbol: 'AAPL', compare: ['SPY'] });
    await saveNow();
    stop();
    expect(puts).toHaveLength(1);
    expect(puts[0]?.body).toMatchObject({ revision: 3, charts: [{ compare: ['SPY'] }] });
  });

  it('saves a change made before the answer that no layout is stored yet', async () => {
    backend({});
    const stop = startLayoutSync();
    useChartStore.getState().setSymbol('TSLA');
    await waitFor(
      () => {
        expect(puts).toHaveLength(1);
      },
      { timeout: 3000 },
    );
    stop();
    expect(puts[0]?.body).toMatchObject({ revision: 0, charts: [{ symbol: 'TSLA' }] });
  });

  it('saves nothing until the stored layout could be read, then retries the read', async () => {
    let up = false;
    puts = [];
    stubApi({
      '/api/layouts/Unnamed': (_url, init) => {
        if (!up) return Promise.reject(new TypeError('Failed to fetch'));
        if (init?.method === 'PUT') {
          puts.push({ name: 'Unnamed', body: {} });
          return jsonResponse({ name: 'Unnamed', revision: 1, charts: [{ symbol: 'AAPL' }] });
        }
        return jsonResponse({ title: 'Not found', status: 404, code: 'layout_not_found' }, 404);
      },
    });
    const stop = startLayoutSync([10]);
    await waitFor(() => {
      expect(useLayoutStore.getState().status).toBe('error');
    });
    await saveNow();
    expect(puts).toEqual([]);
    up = true;
    await waitFor(() => {
      expect(useLayoutStore.getState().status).toBe('saved');
    });
    await saveNow();
    stop();
    expect(puts).toHaveLength(1);
  });

  it('opens a layout: chart, indicators (uids go on after theirs), view later; clears undo', () => {
    useHistoryStore.setState({
      past: [
        {
          kind: 'chart',
          before: { symbol: 'A', interval: '1D' },
          after: { symbol: 'B', interval: '1D' },
        },
      ],
    });
    applyLayout({
      name: 'Swing',
      revision: 2,
      grid: '1x1',
      active: 0,
      sync: DEFAULT_SYNC,
      charts: [
        {
          symbol: 'NVDA',
          interval: '1W',
          chartType: 'line',
          lineSource: 'high',
          scaleMode: 'log',
          autoScale: true,
          adjusted: true,
          indicators: [{ uid: 'ema-7', id: 'ema', params: {}, styles: {}, visible: true }],
          stretches: { 'ema-7': 0.5 },
          visibleRange: null,
          compare: ['SPY'],
          periods: [LAST_YEAR],
          equityCompare: null,
          backdrop: 'topo',
        },
      ],
    });
    expect(currentLayout().charts).toMatchObject([
      {
        symbol: 'NVDA',
        interval: '1W',
        chartType: 'line',
        lineSource: 'high',
        compare: ['SPY'],
        periods: [LAST_YEAR],
        backdrop: 'topo',
      },
    ]);
    expect(useChartStore.getState().backdrop).toBe('topo');
    expect(useIndicatorStore.getState().add('sma', {})).toBe('sma-8');
    expect(useLayoutStore.getState()).toMatchObject({ name: 'Swing', revision: 2 });
    expect(useLayoutStore.getState().pending[0]?.stretches).toEqual({ 'ema-7': 0.5 });
    expect(useHistoryStore.getState().past).toEqual([]);
  });

  it('on the phone shows the computer’s layout and never saves one (PH1)', async () => {
    localStorage.setItem('chartlab.phone', '1');
    backend({ Unnamed: 3 });
    const stop = startLayoutSync();
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('NVDA');
    });
    useChartStore.getState().setSymbol('MSFT');
    await saveNow();
    saveLayoutNow();
    expect(useUiStore.getState().toast?.message).toBe('Layouts are saved on the computer');
    expect(puts).toEqual([]);
    stop();
  });

  it('saves under a new name, and refuses a taken one', async () => {
    backend({ Swing: 1 });
    expect(await saveAs('Swing', { replace: false })).toBe(false);
    backend({});
    expect(await saveAs('Swing', { replace: false })).toBe(true);
    expect(useLayoutStore.getState()).toMatchObject({ name: 'Swing', revision: 1 });
  });
});

describe('a window on a page, a second screen’s (FL1)', () => {
  /** A window opened on `view`, in App's order: its chart mounts, the sync starts, and only then
   *  is the address read. */
  async function openOn(
    view: 'portfolio' | 'chart',
    stored = { Unnamed: 3 },
    on = [EMA as object],
  ) {
    backend(stored, on);
    scheduleSave();
    const stop = startLayoutSync();
    useUiStore.setState({ view });
    await waitFor(() => {
      expect(useLayoutStore.getState().revision).toBe(3);
    });
    return stop;
  }

  it('saves no layout, as it closes too, while nothing is chosen in it', async () => {
    const stop = await openOn('portfolio');
    useChartStore.getState().setSymbol('TSLA');
    markRead(); // the start-up settings' chart, not the user's choice
    window.dispatchEvent(new Event('pagehide'));
    await saveNow(); // joins a save the closing window would have started
    stop();
    expect(puts).toEqual([]);
  });

  it('saves what is chosen on the page (an indicator from the chat), the chart never shown', async () => {
    const stop = await openOn('portfolio');
    useChartStore.getState().setSymbol('TSLA');
    await saveNow();
    await saveNow(); // nothing more was chosen
    stop();
    expect(puts.map((p) => p.body)).toMatchObject([{ revision: 3, charts: [{ symbol: 'TSLA' }] }]);
  });

  it('a symbol clicked on the page takes the chart another window went on changing', async () => {
    const stored = { Unnamed: 3 };
    const on: object[] = [EMA];
    const stop = await openOn('portfolio', stored, on);
    on.push(indicator('rsi-8', 'rsi')); // added in the main window, and saved
    stored.Unnamed = 5;
    useChartStore.getState().setSymbol('TSLA');
    useUiStore.getState().setView('chart');
    await waitFor(() => {
      expect(useLayoutStore.getState()).toMatchObject({ revision: 6, status: 'saved' });
    });
    expect(useChartStore.getState().symbol).toBe('TSLA');
    expect(useIndicatorStore.getState().instances.map((i) => i.uid)).toEqual(['ema-7', 'rsi-8']);
    expect(puts.at(-1)?.body).toMatchObject({
      revision: 5,
      charts: [
        { symbol: 'TSLA', visible_range: null, indicators: [{ uid: 'ema-7' }, { uid: 'rsi-8' }] },
      ],
    });
    // While its chart is shown, it wins, as in any window.
    on.pop();
    stored.Unnamed = 9;
    useChartStore.getState().setSymbol('JPM');
    await saveNow();
    expect(puts.at(-1)?.body).toMatchObject({
      revision: 9,
      charts: [{ symbol: 'JPM', indicators: [{ uid: 'ema-7' }, { uid: 'rsi-8' }] }],
    });
    // Back on the page and another symbol clicked: again on top of the stored layout.
    useUiStore.getState().setView('markets');
    on.push(indicator('macd-9', 'macd'));
    stored.Unnamed = 20;
    useChartStore.getState().setSymbol('XLK');
    useUiStore.getState().setView('chart');
    await waitFor(() => {
      expect(useLayoutStore.getState()).toMatchObject({ revision: 21, status: 'saved' });
    });
    stop();
    expect(puts.at(-1)?.body).toMatchObject({
      revision: 20,
      charts: [{ symbol: 'XLK', indicators: [{ uid: 'ema-7' }, { uid: 'macd-9' }] }],
    });
  });

  it('saves a change made on its chart, a page open by the time it does', async () => {
    const stop = await openOn('chart');
    useChartStore.getState().setSymbol('TSLA');
    useUiStore.setState({ view: 'portfolio' });
    await saveNow(); // the delayed save
    stop();
    expect(puts).toHaveLength(1);
  });

  it('saves when asked to (Ctrl+S), and says so', async () => {
    const stop = await openOn('portfolio');
    useChartStore.getState().setSymbol('TSLA');
    saveLayoutNow();
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Saved “Unnamed”');
    });
    stop();
    expect(puts).toHaveLength(1);
  });
});

describe('layouts across LP7 (Baseline, Indexed to 100)', () => {
  /** A layout saved before LP7 (the backend's snapshot of it) served as the open layout. */
  function serve(stored: Record<string, unknown>) {
    puts = [];
    stubApi({
      '/api/layouts/Unnamed': (_url, init) => {
        if (init?.method !== 'PUT') return jsonResponse({ ...stored, name: 'Unnamed' });
        const body = JSON.parse(init.body as string) as Record<string, unknown>;
        puts.push({ name: 'Unnamed', body });
        return jsonResponse({ ...body, name: 'Unnamed', revision: 2, schema_version: 2 });
      },
    });
  }

  it('reads a layout saved before LP7 as before, and saves it back unchanged', async () => {
    const before = JSON.parse(
      readFileSync(
        join(import.meta.dirname, '../../../backend/tests/fixtures/lp7_layout_before.json'),
        'utf8',
      ),
    ) as { charts: Record<string, unknown>[] };
    serve({ ...before, revision: 1 });
    const stop = startLayoutSync();
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('AAPL');
    });
    expect(currentLayout().charts.map((c) => [c.chartType, c.scaleMode])).toEqual([
      ['area', 'percent'],
      ['line', 'log'],
      ['heikin_ashi', 'normal'],
      ['hollow', 'normal'],
    ]);
    await saveNow();
    stop();
    const saved = puts[0]?.body['charts'] as Record<string, unknown>[];
    expect(saved.map((c) => [c['chart_type'], c['scale_mode'], c['line_source']])).toEqual(
      before.charts.map((c) => [c['chart_type'], c['scale_mode'], c['line_source']]),
    );
  });

  it('round trips Baseline and the indexed scale, and an unknown value reads as the default', async () => {
    const chart = { symbol: 'NVDA', interval: '1D', chart_type: 'baseline', scale_mode: 'indexed' };
    serve({
      revision: 1,
      grid: '1x2',
      active: 0,
      charts: [chart, { ...chart, symbol: 'SPY', chart_type: 'kagi', scale_mode: 'ln' }],
    });
    const stop = startLayoutSync();
    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('NVDA');
    });
    stop();
    expect(currentLayout().charts.map((c) => [c.chartType, c.scaleMode])).toEqual([
      ['baseline', 'indexed'],
      ['candles', 'normal'],
    ]);
  });
});
