import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import type { IndicatorInfo } from '../api/indicators.ts';
import {
  CHART_DEFAULTS,
  checkedAgainst,
  newChart,
  sanitizeChartDefaults,
  type DefaultChart,
} from './chartDefaults.ts';
import { useChartStore } from './chartStore.ts';
import { useIndicatorStore, type IndicatorInstance } from './indicatorStore.ts';
import { appDefaults, changedPaths, currentDocument, setDocument } from './settingsSync.ts';
import { useSettingsStore } from './settingsStore.ts';
import { setGrid, setSync, startWorkspaceSync, useWorkspaceStore } from './workspaceStore.ts';

const rsi = (uid: string, params = {}): IndicatorInstance => ({
  uid,
  id: 'rsi',
  params,
  styles: { rsi: { color: '#ff0000', lineWidth: 3 } },
  visible: true,
});

const DC: DefaultChart = {
  interval: '1h',
  chartType: 'line',
  lineSource: 'high',
  scaleMode: 'log',
  indicators: [rsi('rsi-4', { length: 9 }), { ...rsi('ema-9'), id: 'ema', styles: {} }],
};

const spec = (id: string, outputs: string[], params: IndicatorInfo['params']): IndicatorInfo => ({
  id,
  version: 1,
  name: id,
  shortName: id,
  category: 'oscillators',
  categoryLabel: '',
  overlay: false,
  params,
  outputs: outputs.map((name) => ({
    name,
    label: name,
    plot: 'line',
    color: '#000000',
    lineWidth: 1,
    style: {},
    requires: null,
    readable: true,
  })),
  levels: [],
  levelFill: null,
  learnSlug: id,
  description: '',
  intradayOnly: false,
  higherInterval: true,
});

const LENGTH = {
  name: 'length',
  type: 'int' as const,
  default: 14,
  label: 'Length',
  min: 2,
  max: 100,
  step: 1,
  options: [],
  optionLabels: [],
  requires: null,
};

let stop: () => void = () => undefined;

beforeEach(() => {
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
  stop = startWorkspaceSync();
});

afterEach(() => {
  stop();
});

describe('chart defaults (DEF4)', () => {
  it('are today’s look, and a bad value falls back to it', () => {
    expect(sanitizeChartDefaults(undefined)).toEqual(CHART_DEFAULTS);
    expect(
      sanitizeChartDefaults({
        grid: 'dots',
        barsAtOpen: 20,
        rightMargin: 2.5,
        split: { columns: 900 },
        smallChart: 'big',
        defaultChart: { interval: '7m' },
        profile: { rows: 4, valueAreaPct: 99.5, widthPct: 'wide' },
      }),
    ).toEqual(CHART_DEFAULTS);
    expect(sanitizeChartDefaults({ smallChart: null }).smallChart).toBeNull();
  });

  it('map to the document and back, the default chart as one leaf', () => {
    const before = appDefaults();
    const chart = {
      ...CHART_DEFAULTS,
      grid: 'horizontal' as const,
      crosshair: 'ohlc' as const,
      legend: 'change' as const,
      barsAtOpen: 300,
      rightMargin: 0,
      sessionBreaks: true,
      countdown: true,
      navigator: false,
      laneStyle: 'filled' as const,
      extended: true,
      adjusted: false,
      split: { columns: 600, rows: 300 },
      smallChart: null,
      defaultChart: DC,
      profile: { rows: 40, valueAreaPct: 80, widthPct: 30 },
    };
    useSettingsStore.getState().set({ chart });
    const doc = currentDocument();
    expect(doc.chart.default_chart?.indicators?.[0]?.styles).toEqual({
      rsi: { color: '#ff0000', line_width: 3, line_style: null, visible: true },
    });
    expect(changedPaths(before, doc)).toContain('chart.default_chart');
    expect(changedPaths(before, doc)).not.toContain('chart.default_chart.interval');
    useSettingsStore.setState(useSettingsStore.getInitialState());
    setDocument(doc);
    expect(useSettingsStore.getState().chart).toEqual(chart);
  });

  it('keep Baseline and the indexed scale in the default chart (LP7)', () => {
    const chart = {
      ...CHART_DEFAULTS,
      defaultChart: { ...DC, chartType: 'baseline' as const, scaleMode: 'indexed' as const },
    };
    useSettingsStore.getState().set({ chart });
    const doc = currentDocument();
    expect(doc.chart.default_chart).toMatchObject({
      chart_type: 'baseline',
      scale_mode: 'indexed',
    });
    useSettingsStore.setState(useSettingsStore.getInitialState());
    setDocument(doc);
    expect(useSettingsStore.getState().chart.defaultChart).toMatchObject({
      chartType: 'baseline',
      scaleMode: 'indexed',
    });
  });

  it('keep an indicator’s interval in the default chart, and none on one without (LP8)', () => {
    const chart = {
      ...CHART_DEFAULTS,
      defaultChart: {
        ...DC,
        indicators: [{ ...rsi('rsi-4'), interval: '1D' as const }, rsi('rsi-5')],
      },
    };
    useSettingsStore.getState().set({ chart });
    const doc = currentDocument();
    const [daily, plain] = doc.chart.default_chart?.indicators ?? [];
    expect(daily).toMatchObject({ interval: '1D' });
    expect(plain).not.toHaveProperty('interval');
    useSettingsStore.setState(useSettingsStore.getInitialState());
    setDocument(doc);
    const back = useSettingsStore.getState().chart.defaultChart?.indicators ?? [];
    expect(back[0]?.interval).toBe('1D');
    expect(back[1]).not.toHaveProperty('interval');
  });

  it('drop quietly what the registry no longer has', () => {
    const registry = [spec('rsi', ['rsi'], [LENGTH])];
    expect(checkedAgainst({ ...DC, indicators: [rsi('rsi-1')] }, registry).indicators).toEqual([
      rsi('rsi-1'),
    ]);
    const checked = checkedAgainst(
      {
        ...DC,
        indicators: [rsi('rsi-1', { length: 500, gone: 3 }), { ...rsi('ema-2'), id: 'ema' }],
      },
      registry,
    );
    // ema is gone; the out-of-range length and the unknown param leave (the registry's default).
    expect(checked.indicators).toEqual([rsi('rsi-1')]);
    const same = { ...DC, indicators: [rsi('rsi-1', { length: 9 })] };
    expect(checkedAgainst(same, registry)).toBe(same);
    const styled = checkedAgainst(same, [spec('rsi', ['other'], [LENGTH])]);
    expect(styled.indicators[0]?.styles).toEqual({});
  });

  it('a new chart: the symbol from the active one, the rest from the default chart', () => {
    const active = {
      symbol: 'MSFT',
      interval: '1W' as const,
      chartType: 'bars' as const,
      lineSource: 'close' as const,
    };
    const fresh = newChart({ ...CHART_DEFAULTS, defaultChart: DC, extended: true }, active, false, [
      rsi('rsi-7'),
    ]);
    expect(fresh.chart).toMatchObject({
      symbol: 'MSFT',
      interval: '1h',
      chartType: 'line',
      lineSource: 'high',
      scaleMode: 'log',
      extended: true,
      adjusted: true,
      compare: [],
    });
    expect(fresh.instances.map((i) => i.uid)).toEqual(['rsi-8', 'ema-9']);
    expect(fresh.instances[0]?.params).toEqual({ length: 9 });
    // Sync interval on: the active chart's interval wins.
    expect(newChart({ ...CHART_DEFAULTS, defaultChart: DC }, active, true, []).chart.interval).toBe(
      '1W',
    );
  });

  it('opens every new cell of the grid with it, the uids unique across the charts', () => {
    useChartStore.setState({ symbol: 'MSFT', compare: ['SPY'] });
    useIndicatorStore.getState().add('ema', {});
    useSettingsStore.getState().set({ chart: { ...CHART_DEFAULTS, defaultChart: DC } });
    const open = useWorkspaceStore.getState().charts[0];
    setSync('interval', false);
    setGrid('2x2');
    const charts = useWorkspaceStore.getState().charts;
    expect(charts[0]).toEqual(open);
    const uids = charts.flatMap((c) => c?.instances.map((i) => i.uid) ?? []);
    expect(new Set(uids).size).toBe(uids.length);
    // The active chart's next indicator is past the new charts' uids too.
    expect(uids).not.toContain(useIndicatorStore.getState().add('rsi', {}));
    for (const c of charts.slice(1)) {
      expect(c?.chart).toMatchObject({
        symbol: 'MSFT',
        interval: '1h',
        scaleMode: 'log',
        compare: [],
      });
      expect(c?.instances.map((i) => i.id)).toEqual(['rsi', 'ema']);
    }
  });

  it('without a default chart a new cell opens as today', () => {
    useChartStore.setState({ symbol: 'MSFT', interval: '1W', chartType: 'line' });
    setGrid('1x2');
    expect(useWorkspaceStore.getState().charts[1]?.chart).toMatchObject({
      symbol: 'MSFT',
      interval: '1W',
      chartType: 'line',
    });
    expect(useWorkspaceStore.getState().charts[1]?.instances).toEqual([]);
  });
});
