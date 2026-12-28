import type { Bar } from '../api/bars.ts';
import { ChartEngine, DEFAULT_DISPLAY, type IndicatorLine } from './ChartEngine.ts';
import { HOLLOW } from './seriesData.ts';
import { FALLBACK_THEME } from './theme.ts';
import { BandFill } from './bandFill.ts';
import { LeadTail } from './leadTail.ts';
import type { Logical } from 'lightweight-charts';

interface FakeSeries {
  kind: string;
  options: Record<string, unknown>;
  setData: ReturnType<typeof vi.fn>;
  update: ReturnType<typeof vi.fn>;
  applyOptions: ReturnType<typeof vi.fn>;
  coordinateToPrice: (y: number) => number;
  priceToCoordinate: (price: number) => number;
  pane: FakePane;
  priceLines: { price: number }[];
  primitives: unknown[];
  getPane: () => FakePane;
  createPriceLine: (options: { price: number }) => { price: number };
  removePriceLine: (line: { price: number }) => void;
  attachPrimitive: (primitive: unknown) => void;
  detachPrimitive: (primitive: unknown) => void;
}

interface FakePane {
  stretch: number;
  paneIndex: () => number;
  getSeries: () => FakeSeries[];
  setStretchFactor: (factor: number) => void;
  getStretchFactor: () => number;
  getHeight: () => number;
  getHTMLElement: () => HTMLElement | null;
  primitives: unknown[];
  attachPrimitive: (primitive: unknown) => void;
}

const lwc = vi.hoisted(() => {
  const state = {
    chartOptions: undefined as unknown,
    appliedOptions: [] as unknown[],
    rightOffset: 5,
    series: [] as FakeSeries[],
    panes: [] as FakePane[],
    crosshair: undefined as
      | ((param: {
          time?: unknown;
          logical?: number;
          point?: { x: number; y: number };
          paneIndex?: number;
        }) => void)
      | undefined,
    priceScaleOptions: new Map<string, unknown>(),
    scrollToRealTime: vi.fn(),
    scrollToPosition: vi.fn(),
    removed: [] as FakeSeries[],
    visible: null as { from: number; to: number } | null,
    rangeHandler: undefined as ((range: { from: number; to: number } | null) => void) | undefined,
    setVisibleLogicalRange: vi.fn(),
    watermarks: [] as { options: unknown; detached: boolean }[],
    priceRanges: [] as { from: number; to: number }[],
    click: undefined as ((param: unknown) => void) | undefined,
    markerPlugins: [] as {
      series: unknown;
      markers: unknown[];
      detached: boolean;
      setMarkers: (markers: unknown[]) => void;
      detach: () => void;
    }[],
    remove: vi.fn(),
    unsubscribe: vi.fn(),
  };
  const pane = (): FakePane => {
    const element = document.createElement('div');
    const self: FakePane = {
      stretch: 1,
      paneIndex: () => state.panes.indexOf(self),
      getSeries: () => state.series.filter((s) => s.pane === self),
      setStretchFactor: (factor) => {
        self.stretch = factor;
      },
      getStretchFactor: () => self.stretch,
      // 600 px shared by the panes' stretch factors, as the library lays them out.
      getHeight: () => (600 * self.stretch) / state.panes.reduce((sum, p) => sum + p.stretch, 0),
      getHTMLElement: () => element,
      primitives: [],
      attachPrimitive: (primitive) => {
        self.primitives.push(primitive);
      },
    };
    return self;
  };
  const chart = {
    addSeries: (definition: { kind: string }, options: Record<string, unknown>, index = 0) => {
      while (state.panes.length <= index) state.panes.push(pane());
      const target = state.panes[index] ?? pane();
      const series: FakeSeries = {
        kind: definition.kind,
        options,
        setData: vi.fn(),
        update: vi.fn(),
        applyOptions: vi.fn(),
        coordinateToPrice: (y: number) => 1000 - y,
        priceToCoordinate: (price: number) => 1000 - price,
        pane: target,
        priceLines: [],
        primitives: [],
        getPane: () => target,
        createPriceLine: (line) => {
          series.priceLines.push(line);
          return line;
        },
        removePriceLine: (line) => {
          series.priceLines = series.priceLines.filter((l) => l !== line);
        },
        attachPrimitive: (primitive) => {
          series.primitives.push(primitive);
        },
        detachPrimitive: (primitive) => {
          series.primitives = series.primitives.filter((p) => p !== primitive);
        },
      };
      state.series.push(series);
      return series;
    },
    removeSeries: (series: FakeSeries) => {
      state.removed.push(series);
      state.series = state.series.filter((s) => s !== series);
    },
    panes: () => state.panes,
    removePane: (index: number) => {
      state.panes.splice(index, 1);
    },
    priceScale: (id: string) => ({
      setAutoScale: (on: boolean) => {
        state.priceScaleOptions.set(id, {
          ...(state.priceScaleOptions.get(id) as object),
          autoScale: on,
        });
      },
      setVisibleRange: (range: { from: number; to: number }) => {
        state.priceRanges.push(range);
      },
      applyOptions: (options: unknown) => state.priceScaleOptions.set(id, options),
      options: () => ({ autoScale: true, ...(state.priceScaleOptions.get(id) as object) }),
    }),
    timeScale: () => ({
      coordinateToLogical: (x: number) => x / 10,
      setVisibleLogicalRange: state.setVisibleLogicalRange,
      scrollToRealTime: state.scrollToRealTime,
      scrollToPosition: state.scrollToPosition,
      getVisibleLogicalRange: () => state.visible,
      options: () => ({ rightOffset: state.rightOffset }),
      applyOptions: (options: { rightOffset?: number }) => {
        state.rightOffset = options.rightOffset ?? state.rightOffset;
      },
      subscribeVisibleLogicalRangeChange: (handler: typeof state.rangeHandler) => {
        state.rangeHandler = handler;
      },
      unsubscribeVisibleLogicalRangeChange: () => {
        state.rangeHandler = undefined;
      },
    }),
    subscribeCrosshairMove: (handler: typeof state.crosshair) => {
      state.crosshair = handler;
    },
    unsubscribeCrosshairMove: state.unsubscribe,
    subscribeClick: (handler: typeof state.click) => {
      state.click = handler;
    },
    unsubscribeClick: () => {
      state.click = undefined;
    },
    applyOptions: (options: unknown) => state.appliedOptions.push(options),
    remove: state.remove,
  };
  const createChart = (_container: HTMLElement, options: unknown) => {
    state.chartOptions = options;
    return chart;
  };
  const createSeriesMarkers = (series: unknown, markers: unknown[]) => {
    const plugin = {
      series,
      markers,
      detached: false,
      setMarkers: (next: unknown[]) => {
        plugin.markers = next;
      },
      detach: () => {
        plugin.detached = true;
      },
    };
    state.markerPlugins.push(plugin);
    return plugin;
  };
  const createTextWatermark = (_pane: unknown, options: unknown) => {
    const plugin = {
      options,
      detached: false,
      applyOptions: (next: unknown) => {
        plugin.options = next;
      },
      detach: () => {
        plugin.detached = true;
      },
    };
    state.watermarks.push(plugin);
    return plugin;
  };
  return { state, createChart, createSeriesMarkers, createTextWatermark };
});

vi.mock('lightweight-charts', () => ({
  createChart: lwc.createChart,
  createSeriesMarkers: lwc.createSeriesMarkers,
  createTextWatermark: lwc.createTextWatermark,
  AreaSeries: { kind: 'Area' },
  BarSeries: { kind: 'Bar' },
  BaselineSeries: { kind: 'Baseline' },
  CandlestickSeries: { kind: 'Candlestick' },
  HistogramSeries: { kind: 'Histogram' },
  LineSeries: { kind: 'Line' },
  LineStyle: { Dotted: 1, Dashed: 2 },
  LineType: { Simple: 0, WithSteps: 1 },
  PriceScaleMode: { Normal: 0, Logarithmic: 1, Percentage: 2, IndexedTo100: 3 },
  ColorType: { Solid: 'solid' },
  CrosshairMode: { Normal: 0, Magnet: 1, Hidden: 2, MagnetOHLC: 3 },
}));

const BARS: Bar[] = Array.from({ length: 200 }, (_, i) => ({
  time: `2026-01-${String((i % 28) + 1).padStart(2, '0')}`,
  open: 100 + i,
  high: 102 + i,
  low: 99 + i,
  close: i % 2 === 0 ? 101 + i : 99.5 + i,
  volume: 1000 + i,
}));

const EMA_LINE: IndicatorLine = {
  key: 'ema-1:ma',
  group: 'ema-1',
  output: 'ma',
  ownPane: false,
  plot: 'line',
  values: [],
  color: '#ff6d00',
  lineWidth: 2,
  visible: true,
  style: {},
  levels: [],
  levelFill: null,
  displayShift: 0,
};

let frames: FrameRequestCallback[] = [];

beforeEach(() => {
  lwc.state.series = [];
  lwc.state.panes = [];
  lwc.state.crosshair = undefined;
  lwc.state.priceScaleOptions.clear();
  lwc.state.removed = [];
  lwc.state.visible = null;
  lwc.state.rightOffset = 5;
  lwc.state.rangeHandler = undefined;
  lwc.state.appliedOptions = [];
  lwc.state.watermarks = [];
  lwc.state.priceRanges = [];
  lwc.state.setVisibleLogicalRange.mockClear();
  lwc.state.remove.mockClear();
  frames = [];
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => frames.push(cb));
  vi.stubGlobal('cancelAnimationFrame', () => {
    frames = [];
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function flushFrames(): void {
  const pending = frames;
  frames = [];
  for (const cb of pending) cb(0);
}

function engine(container = document.createElement('div')): {
  engine: ChartEngine;
  candles: FakeSeries;
  volume: FakeSeries;
} {
  const instance = new ChartEngine(container, FALLBACK_THEME);
  // Volume is added first so the main series draws on top of it.
  const [volume, candles] = lwc.state.series;
  if (candles === undefined || volume === undefined) throw new Error('series not created');
  return { engine: instance, candles, volume };
}

describe('ChartEngine', () => {
  it('shows resizable pane separators that light up on hover', () => {
    engine();
    expect(lwc.state.chartOptions).toMatchObject({
      layout: {
        panes: {
          enableResize: true,
          separatorColor: FALLBACK_THEME.border,
          separatorHoverColor: 'rgba(41, 98, 255, 0.35)',
        },
      },
    });
  });

  it('draws no attribution logo (it is in About, ADR 0101) and auto-sizes to its container', () => {
    engine();
    expect(lwc.state.chartOptions).toMatchObject({
      autoSize: true,
      layout: { attributionLogo: false },
    });
  });

  it('creates candles on the price scale and volume on its own scale', () => {
    const { candles, volume } = engine();
    expect(candles.kind).toBe('Candlestick');
    expect(candles.options).toMatchObject({ upColor: FALLBACK_THEME.up });
    expect(volume.kind).toBe('Histogram');
    expect(volume.options).toMatchObject({
      priceScaleId: 'volume',
      priceFormat: { type: 'volume' },
    });
    expect(lwc.state.priceScaleOptions.get('volume')).toEqual({
      scaleMargins: { top: 0.85, bottom: 0 }, // quiet volume, the default
    });
  });

  it('sets candle and volume data and jumps to the latest bars on reset', () => {
    const { engine: chart, candles, volume } = engine();
    chart.setBars(BARS, { decimals: 3, hasVolume: true, resetView: true });

    expect(candles.setData).toHaveBeenCalledWith(
      expect.arrayContaining([{ time: BARS[0]?.time, open: 100, high: 102, low: 99, close: 101 }]),
    );
    expect(candles.applyOptions).toHaveBeenCalledWith({
      priceFormat: { type: 'price', precision: 3, minMove: 0.001 },
    });
    const volumeData = volume.setData.mock.calls[0]?.[0] as { color: string }[];
    expect(volumeData).toHaveLength(200);
    expect(volumeData[0]?.color).toBe('rgba(8, 153, 129, 0.2)');
    expect(volumeData[1]?.color).toBe('rgba(242, 54, 69, 0.2)');
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenCalledWith({ from: 50, to: 204 });
  });

  it('draws provisional bars and their volume faded', () => {
    const { engine: chart, candles, volume } = engine();
    const intraday = BARS.slice(0, 3).map((bar, i) => ({ ...bar, time: 1_770_301_800 + 60 * i }));
    chart.setBars(intraday, {
      decimals: 2,
      hasVolume: true,
      resetView: true,
      provisionalFrom: 1_770_301_860,
    });
    const points = candles.setData.mock.calls[0]?.[0] as { color?: string }[];
    expect(points[0]?.color).toBeUndefined();
    expect(points[1]?.color).toMatch(/^rgba\(.*, 0\.4\)$/);
    expect(points[2]?.color).toMatch(/^rgba\(.*, 0\.4\)$/);
    const bars = volume.setData.mock.calls[0]?.[0] as { color: string }[];
    expect(bars[0]?.color).toMatch(/, 0\.2\)$/);
    expect(bars[1]?.color).toMatch(/, 0\.08\d*\)$/); // 0.2 * 0.4
  });

  it('moves only the last bar with a live price, faded while it is provisional', () => {
    const { engine: chart, candles } = engine();
    const intraday = BARS.slice(0, 3).map((bar, i) => ({ ...bar, time: 1_770_301_800 + 60 * i }));
    chart.setBars(intraday, {
      decimals: 2,
      hasVolume: true,
      resetView: true,
      provisionalFrom: 1_770_301_920,
    });
    const last = intraday[2];
    expect(chart.setLastPrice(150)).toEqual({ ...last, close: 150, high: 150 });
    expect(chart.setLastPrice(90)).toEqual({ ...last, close: 90, high: 150, low: 90 });
    expect(candles.setData).toHaveBeenCalledTimes(1); // no reload
    expect(candles.update).toHaveBeenCalledTimes(2);
    expect(candles.update.mock.calls[1]?.[0]).toMatchObject({
      open: last?.open,
      high: 150,
      low: 90,
      close: 90,
      color: expect.stringMatching(/, 0\.4\)$/) as string,
    });
    expect(chart.barAt(1)).toEqual(intraday[1]); // the bars before it are untouched
  });

  it('colours a hollow live bar against the previous close, like the bars before it', () => {
    const { engine: chart } = engine();
    chart.setChartType('hollow');
    const before = { time: 1_770_301_800, open: 101, high: 102, low: 99, close: 100, volume: 1 };
    const last = { time: 1_770_301_860, open: 98, high: 99, low: 97.5, close: 98, volume: 1 };
    chart.setBars([before, last], { decimals: 2, hasVolume: true, resetView: true });
    chart.setLastPrice(99); // above its own open, below the previous close: still a down bar
    // Whichever series is the main one now (the chart type made a new one).
    const drawn = lwc.state.series.flatMap((s) => s.update.mock.calls.map((c) => c[0] as object));
    expect(drawn).toHaveLength(1);
    expect(drawn[0]).toMatchObject({ close: 99, borderColor: FALLBACK_THEME.down });
  });

  it('has no last bar to move before any bars', () => {
    expect(engine().engine.setLastPrice(150)).toBeNull();
  });

  it('shows the seconds on the axis for bars to the second', () => {
    const { engine: chart } = engine();
    const seconds = BARS.slice(0, 3).map((bar, i) => ({ ...bar, time: 1_770_301_800 + 5 * i }));
    chart.setBars(seconds, { decimals: 2, hasVolume: true, resetView: true });
    expect(lwc.state.appliedOptions.at(-1)).toEqual({
      timeScale: { timeVisible: true, secondsVisible: true },
    });
  });

  it('shows the seconds for a thin symbol whose first bars are a minute apart (V5a-8)', () => {
    const { engine: chart } = engine();
    const steps = [0, 60, 65, 70];
    const seconds = steps.map((s, i) => ({ ...BARS[i % BARS.length], time: 1_770_301_800 + s }));
    chart.setBars(seconds as Bar[], { decimals: 2, hasVolume: true, resetView: true });
    expect(lwc.state.appliedOptions.at(-1)).toEqual({
      timeScale: { timeVisible: true, secondsVisible: true },
    });
  });

  it('shows dates only for daily bars', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    expect(lwc.state.appliedOptions).toEqual([
      { timeScale: { timeVisible: false, secondsVisible: false } },
    ]);
  });

  it('shows intraday bars in the display time zone with the time of day', () => {
    const { engine: chart, candles, volume } = engine();
    // 2026-07-06 13:30 UTC = 09:30 New York (EDT) = 16:30 Israel (IDT, UTC+3).
    const hourly: Bar[] = [{ ...BARS[0], time: 1_783_344_600 } as Bar];
    chart.setBars(hourly, { decimals: 2, hasVolume: true, resetView: true });

    const israel = 1_783_344_600 + 3 * 3600;
    expect(lwc.state.appliedOptions).toEqual([
      { timeScale: { timeVisible: true, secondsVisible: false } },
    ]);
    expect(candles.setData).toHaveBeenCalledWith([expect.objectContaining({ time: israel })]);
    expect(volume.setData).toHaveBeenCalledWith([expect.objectContaining({ time: israel })]);

    chart.setBars(hourly, { decimals: 2, hasVolume: true, resetView: false, timeZone: 'UTC' });
    expect(candles.setData).toHaveBeenLastCalledWith([
      expect.objectContaining({ time: 1_783_344_600 }),
    ]);
  });

  it('keeps the viewport when the same data set is refreshed', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: false });
    expect(lwc.state.setVisibleLogicalRange).not.toHaveBeenCalled();
  });

  it('applies Settings › Chart: grid, crosshair, right margin and the bars at opening (DEF4)', () => {
    const { engine: chart } = engine();
    chart.setDisplay({
      ...DEFAULT_DISPLAY,
      grid: 'horizontal',
      crosshair: 'ohlc',
      rightMargin: 12,
      barsAtOpen: 50,
    });
    expect(lwc.state.appliedOptions).toContainEqual(
      expect.objectContaining({
        grid: { vertLines: { visible: false }, horzLines: { visible: true } },
        crosshair: { mode: 3 },
      }),
    );
    expect(lwc.state.rightOffset).toBe(12);
    const bars = Array.from({ length: 200 }, (_, i) => ({
      time: 1_000 + i * 60,
      open: 1,
      high: 2,
      low: 0.5,
      close: 1.5,
      volume: 10,
    }));
    chart.setBars(bars, { decimals: 2, hasVolume: true, resetView: true });
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenLastCalledWith({ from: 150, to: 211 });
  });

  it('makes room for a forecast, and keeps a wider one the user left (QW7-9)', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    lwc.state.setVisibleLogicalRange.mockClear();
    const last = BARS.length - 1;
    const wide = { from: 0, to: last + 60 };
    lwc.state.visible = wide;
    chart.setForecast({
      origin: last,
      close: 1,
      bars: [{ index: last + 20 }],
      outcomes: [],
    } as never);
    expect(lwc.state.rightOffset).toBe(23);
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenLastCalledWith(wide);

    // The room it made itself goes with it.
    lwc.state.setVisibleLogicalRange.mockClear();
    lwc.state.visible = { from: 0, to: last + 23 };
    chart.setForecast(null);
    expect(lwc.state.rightOffset).toBe(5);
    expect(lwc.state.setVisibleLogicalRange).not.toHaveBeenCalled();
  });

  it('hides volume for symbols without it', () => {
    const { engine: chart, volume } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: false, resetView: true });
    expect(volume.applyOptions).toHaveBeenCalledWith({ visible: false });
    expect(volume.setData).toHaveBeenCalledWith([]);
  });

  it('reports the hovered bar index once per frame', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    const seen: (number | null)[] = [];
    chart.onCrosshairMove((index) => seen.push(index));

    lwc.state.crosshair?.({ time: '2026-01-01', logical: 10.2 });
    lwc.state.crosshair?.({ time: '2026-01-02', logical: 11.7 });
    flushFrames();
    lwc.state.crosshair?.({ logical: 300 }); // right of the data: no time
    flushFrames();

    expect(seen).toEqual([12, null]);
  });

  it('stops listening and removes the chart on dispose', () => {
    const { engine: chart } = engine();
    const seen: (number | null)[] = [];
    chart.onCrosshairMove((index) => seen.push(index));
    lwc.state.crosshair?.({ time: '2026-01-01', logical: 1 });

    chart.dispose();
    flushFrames();

    expect(seen).toEqual([]);
    expect(lwc.state.unsubscribe).toHaveBeenCalled();
    expect(lwc.state.remove).toHaveBeenCalled();
  });
  it("keeps each real account's cost line across a change of chart type, and [] removes them (XY16)", () => {
    const { engine: chart, candles } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    chart.setCostLines([
      { price: 101.5, title: 'Leumi cost' },
      { price: 99, title: 'IBI cost' },
    ]);
    expect(candles.priceLines).toEqual([
      expect.objectContaining({
        price: 101.5,
        title: 'Leumi cost',
        axisLabelVisible: true,
        lineStyle: 1, // LineStyle.Dotted
      }),
      expect.objectContaining({ price: 99, title: 'IBI cost' }),
    ]);
    chart.setChartType('line');
    const line = lwc.state.series.at(-1);
    expect(line?.priceLines.map((l) => l.price)).toEqual([101.5, 99]);
    chart.setCostLines([]);
    expect(line?.priceLines).toEqual([]);
  });

  it('keeps the alert lines across a change of chart type (QW3)', () => {
    const { engine: chart, candles } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    chart.alertLines.set([{ id: 'a', level: 101.256, fixed: false }]);
    expect(candles.primitives).toContain(chart.alertLines);
    expect(chart.alertLines.priceAxisViews()[0]?.text()).toBe('101.26');
    chart.setChartType('line');
    expect(lwc.state.series.at(-1)?.primitives).toContain(chart.alertLines);
  });

  it('drags an alert to the symbol’s tick, whatever digits are shown (QW7)', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 0, tick: 2, hasVolume: true, resetView: true });
    const moved = vi.fn();
    chart.alertLines.set([{ id: 'a', level: 900, fixed: false }], moved);
    chart.alertLines.grab({ x: 0, y: 100 });
    chart.alertLines.move({ x: 0, y: 200.257 });
    chart.alertLines.drop(true);
    expect(moved).toHaveBeenCalledWith('a', 799.74);
  });

  it('draws the cursors on every pane once, a new indicator’s too (WV2)', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    chart.setIndicatorLines([
      { ...EMA_LINE, key: 'rsi-1:rsi', group: 'rsi-1', output: 'rsi', ownPane: true },
    ]);
    for (const frame of frames.splice(0)) frame(0);
    chart.setIndicatorLines([]);
    chart.setIndicatorLines([
      { ...EMA_LINE, key: 'rsi-1:rsi', group: 'rsi-1', output: 'rsi', ownPane: true },
    ]);
    for (const frame of frames.splice(0)) frame(0);
    expect(lwc.state.panes.map((pane) => pane.primitives.length)).toEqual([1, 1]);
  });

  it('draws an earlier period up to the last bar, and past it in the room it makes (WV2)', () => {
    const { engine: chart, candles } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    const last = BARS.length - 1;
    const tails = () =>
      (lwc.state.series.find((s) => s.kind !== 'Histogram')?.primitives ?? []).filter(
        (p): p is LeadTail => p instanceof LeadTail,
      );
    const range = (tail: LeadTail | undefined) =>
      tail?.autoscaleInfo(0 as Logical, 500 as Logical)?.priceRange;
    expect(candles.primitives).toEqual(expect.arrayContaining(tails()));

    // From the bar before the last on: two values on bars, then forty more, the last ones higher.
    const values = [100, 110, ...Array.from({ length: 40 }, (_, i) => 120 + i)];
    chart.setPeriods([{ values, over: last - 1 }]);
    const [line, ahead, second] = tails();
    expect(range(line)).toEqual({ minValue: 100, maxValue: 110 });
    expect(range(ahead)).toEqual({ minValue: 110, maxValue: 159 }); // it goes on from the last bar
    expect(range(second)).toBeUndefined();
    expect(lwc.state.rightOffset).toBe(33);

    chart.setChartType('line');
    expect(range(tails()[0])).toEqual({ minValue: 100, maxValue: 110 });

    // One that ended before the last bar takes no room; none takes the lines off.
    chart.setPeriods([{ values: [100], over: 0 }]);
    expect(lwc.state.rightOffset).toBe(5);
    chart.setPeriods([]);
    expect(tails().map(range)).toEqual([undefined, undefined, undefined, undefined]);
  });

  it('swaps the main series for another chart type and re-renders the same bars', () => {
    const { engine: chart, candles } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });

    chart.setChartType('line');
    const line = lwc.state.series.at(-1);
    expect(lwc.state.removed).toEqual([candles]);
    expect(line?.kind).toBe('Line');
    expect(line?.setData).toHaveBeenCalledWith(
      expect.arrayContaining([{ time: BARS[0]?.time, value: 101 }]),
    );

    chart.setChartType('area');
    expect(lwc.state.series.at(-1)?.kind).toBe('Area');
    chart.setChartType('bars');
    expect(lwc.state.series.at(-1)?.kind).toBe('Bar');
    chart.setChartType('bars');
    expect(lwc.state.removed).toHaveLength(3); // same type again: no-op
  });

  it('draws the line source on a Line chart and its compares, the close beside candles', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    chart.setCompare([{ symbol: 'MSFT', bars: BARS }]);
    const lastData = () =>
      lwc.state.series
        .filter((s) => s.kind === 'Line')
        .map((s) => (s.setData.mock.calls.at(-1)?.[0] as { value: number }[])[0]?.value);

    chart.setLineSource('high'); // candles: nothing to redraw, the compare stays on the close
    expect(lastData()).toEqual([BARS[0]?.close]);
    chart.setChartType('line'); // the main line and the compare take the high
    expect(lastData()).toEqual([BARS[0]?.high, BARS[0]?.high]);
    chart.setLineSource('low');
    expect(lastData()).toEqual([BARS[0]?.low, BARS[0]?.low]);
  });

  it('colours hollow candles by close-to-close change', () => {
    const { engine: chart } = engine();
    chart.setChartType('hollow');
    chart.setBars(BARS.slice(0, 2), { decimals: 2, hasVolume: true, resetView: true });
    const data = lwc.state.series.at(-1)?.setData.mock.calls.at(-1)?.[0] as {
      color: string;
      borderColor: string;
    }[];
    // Bar 0 closes above its open (hollow body); bar 1 closes below bar 0's close (red).
    expect(data.map((p) => p.borderColor)).toEqual([FALLBACK_THEME.up, FALLBACK_THEME.down]);
    expect(data.map((p) => p.color)).toEqual(['rgba(0, 0, 0, 0)', FALLBACK_THEME.down]);
  });

  it('repaints with another theme, keeping the bars', () => {
    const { engine: chart, candles } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const light = { ...FALLBACK_THEME, textMuted: '#123456', candleUp: '#00aa00' };
    chart.setTheme(light);

    // The canvas stays transparent (the backdrop shows the theme's background behind it).
    const applied = lwc.state.appliedOptions as {
      layout?: { textColor?: string; background?: { color?: string } };
    }[];
    expect(applied.map((o) => o.layout?.textColor)).toContain('#123456');
    expect(applied.map((o) => o.layout?.background?.color)).toContain('transparent');
    expect(lwc.state.removed).toContain(candles);
    const main = lwc.state.series.at(-1);
    expect(main?.options).toMatchObject({ upColor: '#00aa00' });
    expect(main?.setData).toHaveBeenCalled();
  });

  it("empties a rising candle's body in Terminal mode, on the Candles type only (ER6)", () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    chart.setDisplay({ ...DEFAULT_DISPLAY, hollowUp: true });
    const { up, down } = FALLBACK_THEME;
    expect(lwc.state.series.at(-1)?.options).toMatchObject({
      upColor: HOLLOW,
      borderUpColor: up,
      wickUpColor: up,
      downColor: down,
    });
    chart.setChartType('heikin_ashi');
    expect(lwc.state.series.at(-1)?.options).toMatchObject({ upColor: up });
  });

  it("keeps the last price's line and label on an empty body, in its outline's colour (ER6)", () => {
    const { engine: chart } = engine();
    chart.setDisplay({ ...DEFAULT_DISPLAY, hollowUp: true });
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const main = lwc.state.series.at(-1);
    // The library takes them from the body, which a rising candle no longer has.
    expect(main?.applyOptions).toHaveBeenLastCalledWith({ priceLineColor: FALLBACK_THEME.up });
    chart.setLastPrice(90); // it falls: a filled body again, the library's own colour
    expect(main?.applyOptions).toHaveBeenLastCalledWith({ priceLineColor: '' });
    // Scrolled back, the label is the last bar in view's: bar 0 rises, bar 1 falls.
    const scroll = (to: number) => {
      lwc.state.visible = { from: 0, to };
      lwc.state.rangeHandler?.({ from: 0, to });
    };
    scroll(0.6);
    expect(main?.applyOptions).toHaveBeenLastCalledWith({ priceLineColor: FALLBACK_THEME.up });
    scroll(1.2);
    expect(main?.applyOptions).toHaveBeenLastCalledWith({ priceLineColor: '' });
  });

  it("gives a Hollow candle's outline to the last price's label, which its empty body hid", () => {
    const { engine: chart } = engine();
    chart.setChartType('hollow');
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    // Bar 2 closes above its open (an empty body) and above bar 1's close (the up outline).
    expect(lwc.state.series.at(-1)?.applyOptions).toHaveBeenLastCalledWith({
      priceLineColor: FALLBACK_THEME.up,
    });
  });

  it("draws the price and the volume in the candles' colours, not the gains' (ER6)", () => {
    const amber = { ...FALLBACK_THEME, candleUp: '#ffc04d', candleDown: '#8f6b2e' };
    const instance = new ChartEngine(document.createElement('div'), amber);
    instance.setBars(BARS.slice(0, 2), { decimals: 2, hasVolume: true, resetView: true });
    const [volume, candles] = lwc.state.series.slice(-2);
    expect(candles?.options).toMatchObject({ upColor: '#ffc04d', downColor: '#8f6b2e' });
    const points = volume?.setData.mock.calls.at(-1)?.[0] as { color: string }[];
    expect(points.map((p) => p.color)).toEqual([
      'rgba(255, 192, 77, 0.2)',
      'rgba(143, 107, 46, 0.2)',
    ]);
  });

  it('reports the pointer and clicks on the price pane, past the last bar too', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const pointer = vi.fn();
    const click = vi.fn();
    chart.onPointer(pointer);
    chart.onClick(click);
    lwc.state.crosshair?.({ logical: 5.4, point: { x: 30, y: 40 }, paneIndex: 0 });
    expect(pointer).toHaveBeenLastCalledWith({ logical: 5.4, price: 960, x: 30, y: 40 });
    lwc.state.crosshair?.({ logical: 1, point: { x: 30, y: 40 }, paneIndex: 1 }); // an indicator pane
    expect(pointer).toHaveBeenLastCalledWith(null);
    lwc.state.click?.({ logical: 4, point: { x: 20, y: 10 }, paneIndex: 0 });
    expect(click).toHaveBeenCalledWith({ logical: 4, price: 990, x: 20, y: 10 });
  });

  it("merges the calendar's and your trades' markers into one list, a click on one reported", () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 4), { decimals: 2, hasVolume: true, resetView: true });
    chart.setSignals([{ index: 2, kind: 'long_entry' }]);
    chart.setEventMarks([
      { index: 3, id: 'event:e', position: 'aboveBar', shape: 'circle', tone: 'line', text: 'E' },
      {
        index: 1,
        id: 'fill:1',
        position: 'atPriceMiddle',
        shape: 'arrowUp',
        tone: 'up',
        price: 950,
      },
      { index: 9, id: 'event:gone', position: 'aboveBar', shape: 'circle', tone: 'warning' },
    ]);
    const plugin = lwc.state.markerPlugins.at(-1);
    expect(plugin?.markers).toMatchObject([
      { time: '2026-01-02', id: 'fill:1', position: 'atPriceMiddle', price: 950 },
      { time: '2026-01-03', shape: 'arrowUp', position: 'belowBar' }, // the signal: nothing lost
      { time: '2026-01-04', id: 'event:e', text: 'E' },
    ]);

    const marker = vi.fn();
    const click = vi.fn();
    chart.onMarkerClick(marker);
    chart.onClick(click);
    const at = { logical: 1, point: { x: 20, y: 10 }, paneIndex: 0 };
    lwc.state.click?.({ ...at, hoveredInfo: { objectId: 'fill:1' } });
    expect(marker).toHaveBeenCalledWith('fill:1');
    expect(click).not.toHaveBeenCalled(); // no drawing placed by a marker's click
    lwc.state.click?.({ ...at, hoveredInfo: { objectId: 'a price line' } });
    expect(click).toHaveBeenCalledTimes(1);

    chart.setEventMarks([]);
    expect(lwc.state.markerPlugins.at(-1)?.markers).toHaveLength(1);
  });

  it('writes the symbol watermark faintly on the price pane, updates it and removes it', () => {
    const { engine: chart } = engine();
    const display = DEFAULT_DISPLAY;
    chart.setDisplay({ ...display, watermark: 'AAPL · 1D' });
    const mark = lwc.state.watermarks[0];
    expect(mark?.options).toMatchObject({
      lines: [{ text: 'AAPL · 1D', color: 'rgba(209, 212, 220, 0.06)' }],
    });
    const removedBefore = lwc.state.removed.length;
    chart.setDisplay({ ...display, watermark: 'MSFT · 1W' });
    expect(lwc.state.watermarks).toHaveLength(1);
    expect(lwc.state.removed).toHaveLength(removedBefore); // only the text: no series rebuilt
    expect(mark?.options).toMatchObject({ lines: [{ text: 'MSFT · 1W' }] });
    chart.setDisplay({ ...display, watermark: null });
    expect(mark?.detached).toBe(true);
  });

  it('shrinks a watermark wider than the chart to it, and fits it again as it is resized (ER5)', () => {
    const container = document.createElement('div');
    let width = 1000;
    Object.defineProperty(container, 'clientWidth', { get: () => width });
    // 50 px a character at 96 px: 25 characters are 1250 px.
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      font: '',
      measureText: (text: string) => ({ width: text.length * 50 }),
    } as unknown as CanvasRenderingContext2D);
    const { engine: chart } = engine(container);
    const size = () =>
      (lwc.state.watermarks[0]?.options as { lines: { fontSize: number }[] }).lines[0]?.fontSize;
    chart.setDisplay({ ...DEFAULT_DISPLAY, watermark: 'AAPL · 1D' }); // 450 px
    expect(size()).toBe(96);
    chart.setDisplay({ ...DEFAULT_DISPLAY, watermark: 'REPLAY · 19/11/2026 14:35' });
    expect(size()).toBe(Math.floor((96 * 850) / 1250)); // 85 % of the chart
    width = 500;
    (chart as unknown as { emitPaneLayout: () => void }).emitPaneLayout();
    expect(size()).toBe(Math.floor((96 * 425) / 1250));
  });

  it('writes "Synthetic" on a synthetic symbol, with or without the symbol watermark', () => {
    const { engine: chart } = engine();
    const display = { ...DEFAULT_DISPLAY, synthetic: true };
    chart.setDisplay({ ...display, watermark: 'SYN:WALK · 1D' });
    const mark = lwc.state.watermarks[0];
    expect(mark?.options).toMatchObject({
      lines: [{ text: 'SYN:WALK · 1D' }, { text: 'Synthetic' }],
    });
    chart.setDisplay({ ...display, watermark: null });
    expect(mark?.options).toMatchObject({ lines: [{ text: 'Synthetic' }] });
    expect(mark?.detached).not.toBe(true);
    chart.setDisplay({ ...display, watermark: null, synthetic: false });
    expect(mark?.detached).toBe(true);
  });

  it('zooms a box in time and, on a normal axis only, in price', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 50), { decimals: 2, hasVolume: true, resetView: true });
    chart.setScale({ mode: 'normal', autoScale: true });
    chart.zoomTo({ x: 100, y: 300 }, { x: 300, y: 100 });
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenLastCalledWith({ from: 10, to: 30 });
    expect(lwc.state.priceRanges).toEqual([{ from: 700, to: 900 }]); // price = 1000 - y
    expect(lwc.state.priceScaleOptions.get('right')).toMatchObject({ autoScale: false });
    chart.setScale({ mode: 'percent', autoScale: true });
    chart.zoomTo({ x: 100, y: 300 }, { x: 200, y: 100 });
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenLastCalledWith({ from: 10, to: 20 });
    expect(lwc.state.priceRanges).toHaveLength(1); // the % axis keeps fitting
  });

  it('maps scale modes and auto-fit to the right price scale', () => {
    const { engine: chart } = engine();
    chart.setScale({ mode: 'log', autoScale: false });
    expect(lwc.state.priceScaleOptions.get('right')).toEqual({ mode: 1, autoScale: false });
    chart.setScale({ mode: 'percent', autoScale: true });
    expect(lwc.state.priceScaleOptions.get('right')).toEqual({ mode: 2, autoScale: true });
    chart.setScale({ mode: 'indexed', autoScale: true });
    expect(lwc.state.priceScaleOptions.get('right')).toEqual({ mode: 3, autoScale: true });
  });

  it("draws Baseline around the first visible bar's line value, moved as the view scrolls", () => {
    const { engine: chart } = engine();
    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: true });
    lwc.state.visible = { from: 10.4, to: 60 };
    chart.setChartType('baseline');
    const baseline = lwc.state.series.at(-1);
    expect(baseline?.kind).toBe('Baseline');
    expect(baseline?.setData).toHaveBeenCalledWith(
      expect.arrayContaining([{ time: BARS[0]?.time, value: 101 }]),
    );
    const level = () =>
      (baseline?.applyOptions.mock.calls as [{ baseValue?: { price: number } }][])
        .map(([o]) => o.baseValue?.price)
        .filter((p) => p !== undefined);
    expect(level()).toEqual([BARS[11]?.close]); // the first bar wholly in view
    lwc.state.visible = { from: 20, to: 70 };
    lwc.state.rangeHandler?.({ from: 20, to: 70 });
    lwc.state.rangeHandler?.({ from: 20, to: 71 }); // the same first bar: not set again
    expect(level()).toEqual([BARS[11]?.close, BARS[20]?.close]);
    chart.setLineSource('high');
    expect(level().at(-1)).toBe(BARS[20]?.high);
  });

  it('reports auto-fit changed on the price axis itself, once per change', () => {
    const container = document.createElement('div');
    const { engine: chart } = engine(container);
    const listener = vi.fn();
    chart.onAutoScaleChange(listener);
    chart.setScale({ mode: 'normal', autoScale: true });

    window.dispatchEvent(new Event('pointerup'));
    expect(listener).not.toHaveBeenCalled();
    // The library turns auto-fit off while the axis is dragged.
    lwc.state.priceScaleOptions.set('right', { mode: 0, autoScale: false });
    window.dispatchEvent(new Event('pointerup'));
    window.dispatchEvent(new Event('pointerup'));
    expect(listener).toHaveBeenCalledExactlyOnceWith(false);
    // ...and back on with a double-click on the axis.
    lwc.state.priceScaleOptions.set('right', { mode: 0, autoScale: true });
    container.dispatchEvent(new Event('dblclick'));
    expect(listener).toHaveBeenLastCalledWith(true);

    chart.scrollToLatest();
    expect(lwc.state.scrollToRealTime).toHaveBeenCalledOnce();
    chart.scrollToLatest(false);
    expect(lwc.state.scrollToRealTime).toHaveBeenCalledOnce();
    expect(lwc.state.scrollToPosition).toHaveBeenCalledExactlyOnceWith(5, false);
  });

  it('keeps the same bars in view when older history is prepended', () => {
    const { engine: chart } = engine();
    const latest = BARS.slice(100);
    chart.setBars(latest, { decimals: 2, hasVolume: true, resetView: true });
    lwc.state.setVisibleLogicalRange.mockClear();
    lwc.state.visible = { from: 10, to: 60 };

    chart.setBars(BARS, { decimals: 2, hasVolume: true, resetView: false });
    expect(lwc.state.setVisibleLogicalRange).toHaveBeenCalledWith({ from: 110, to: 160 });
  });

  it('forwards visible-range changes until disposed', () => {
    const { engine: chart } = engine();
    const seen: unknown[] = [];
    chart.onVisibleRangeChange((range) => seen.push(range));
    lwc.state.rangeHandler?.({ from: 3, to: 40 });
    lwc.state.rangeHandler?.(null);
    chart.dispose();
    expect(seen).toEqual([{ from: 3, to: 40 }, null]);
    expect(lwc.state.rangeHandler).toBeUndefined();
  });

  it('draws indicator lines on the bars and re-sends data only when it changed', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const values = [null, 101, 102];
    chart.setIndicatorLines([
      { ...EMA_LINE, values, color: '#ff6d00', lineWidth: 2, visible: true },
    ]);
    const line = lwc.state.series.at(-1);
    expect(line?.kind).toBe('Line');
    expect(line?.setData).toHaveBeenCalledWith([
      { time: '2026-01-01' },
      { time: '2026-01-02', value: 101 },
      { time: '2026-01-03', value: 102 },
    ]);
    expect(line?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ color: '#ff6d00', lineWidth: 2, visible: true }),
    );

    // Same values, new colour: options only.
    chart.setIndicatorLines([
      { ...EMA_LINE, values, color: '#2962ff', lineWidth: 9, visible: false },
    ]);
    expect(line?.setData).toHaveBeenCalledTimes(1);
    expect(line?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ color: '#2962ff', lineWidth: 4, visible: false }),
    );

    // New bars: the same values array is sent again against the new times.
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: false });
    chart.setIndicatorLines([
      { ...EMA_LINE, values, color: '#2962ff', lineWidth: 2, visible: true },
    ]);
    expect(line?.setData).toHaveBeenCalledTimes(2);

    chart.setIndicatorLines([]);
    expect(lwc.state.removed).toContain(line);
  });

  it('writes a money line’s axis by its own formatter, and again when that changes (QW5)', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const label = () => {
      const { priceFormat } = lwc.state.series.at(-1)?.applyOptions.mock.lastCall?.[0] as {
        priceFormat: { formatter: (v: number) => string };
      };
      return priceFormat.formatter(12_345);
    };
    const line = { ...EMA_LINE, values: [1, 2, 3] };
    chart.setIndicatorLines([{ ...line, axis: (v) => `₪${String(v)}` }]);
    expect(label()).toBe('₪12345');
    chart.setIndicatorLines([{ ...line, axis: () => '••••' }]);
    expect(label()).toBe('••••');
  });

  it('draws a dashed line, hides a display-only output, and shows a fraction axis in %', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const values = [null, 0.1, 0.2];
    chart.setIndicatorLines([
      { ...EMA_LINE, values, style: { line_style: 'dashed', format: 'fraction' } },
      { ...EMA_LINE, key: 'ema-1:src', output: 'src', values, style: { display: 'none' } },
    ]);
    const [dashed, hidden] = lwc.state.series.slice(-2);
    const options = dashed?.applyOptions.mock.lastCall?.[0] as {
      lineStyle: number;
      priceFormat: { type: string; formatter: (v: number) => string };
    };
    expect(options.lineStyle).toBe(2); // LineStyle.Dashed
    expect(options.priceFormat.formatter(0.15)).toBe('15.00%');
    expect(hidden?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ visible: false }),
    );
  });

  it('draws dots without a line for a `dots` style (Parabolic SAR)', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    chart.setIndicatorLines([{ ...EMA_LINE, values: [null, 1, 2], style: { line_style: 'dots' } }]);
    expect(lwc.state.series.at(-1)?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ lineVisible: false, pointMarkersVisible: true }),
    );
    chart.setIndicatorLines([{ ...EMA_LINE, values: [null, 1, 2], style: {} }]);
    expect(lwc.state.series.at(-1)?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ lineVisible: true, pointMarkersVisible: false }),
    );
  });

  it('draws the values past the last bar and fills the cloud ahead in two colours', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const span = (output: string, ahead: number[], style: Record<string, string>) => ({
      ...EMA_LINE,
      key: `ichimoku-1:${output}`,
      group: 'ichimoku-1',
      output,
      values: [null, 1, 2],
      ahead,
      style,
    });
    chart.setIndicatorLines([
      span('span_a', [3, 4], { fill_to: 'span_b', fill: 'green', fill_down: 'red' }),
      span('span_b', [5, 1], {}),
    ]);
    const [a, b] = lwc.state.series.slice(-2);
    const [tailA, fill] = a?.primitives as [LeadTail, BandFill];
    expect(fill).toBeInstanceOf(BandFill);
    expect(tailA).toBeInstanceOf(LeadTail);
    expect(b?.primitives).toHaveLength(1);
    // the tail starts on the last bar (slot 2) and covers the two slots after it
    expect(tailA.autoscaleInfo(0 as Logical, 10 as Logical)).toEqual({
      priceRange: { minValue: 2, maxValue: 4 },
    });
    expect(a?.setData).toHaveBeenCalledWith([
      { time: '2026-01-01' },
      { time: '2026-01-02', value: 1 },
      { time: '2026-01-03', value: 2 },
    ]);

    // without values ahead (a displacement of 1) the tail draws nothing and scales nothing
    chart.setIndicatorLines([span('span_a', [], {}), span('span_b', [], {})]);
    expect(tailA.autoscaleInfo(0 as Logical, 10 as Logical)).toBeNull();
  });

  it("puts the Equity compare dates on its gain pane, on the pane's first line", () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const gain = {
      ...EMA_LINE,
      key: 'equity:espp',
      group: 'equity',
      output: 'espp',
      ownPane: true,
    };
    chart.setIndicatorLines([gain]);
    const host = lwc.state.series.at(-1);
    expect(host?.primitives).toHaveLength(1);
    chart.setIndicatorLines([]);
    expect(lwc.state.removed).toContain(host);
  });

  it("gives the Logic analyzer's lanes a pane as high as their rows (LK9)", () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const own = (group: string): IndicatorLine => ({
      ...EMA_LINE,
      key: `${group}:x`,
      group,
      ownPane: true,
    });
    const wave = { cells: '101', bus: false, color: null };
    const view = (rows: number) =>
      ({ lanes: [wave], style: 'wave', marks: [], forming: 3, rows }) as const;
    chart.setLanes(view(6));
    chart.setIndicatorLines([own('rsi-1'), own('lanes')]);
    const [price, rsi, lanes] = lwc.state.panes;
    expect(lanes?.getSeries()[0]?.primitives).toHaveLength(1);
    expect(lanes?.getHeight()).toBeCloseTo(26 + 6 * 18);
    // The other panes keep their proportions, and it is not one of the saved ones.
    const share = (rsi?.stretch ?? 0) / (price?.stretch ?? 1);
    expect(Object.keys(chart.paneStretches())).toEqual(['rsi-1']);

    // Dragged, it stays until its rows change; then at most 60% of the chart.
    lanes?.setStretchFactor(9);
    chart.setLanes(view(6));
    expect(lanes?.stretch).toBe(9);
    chart.setLanes(view(8));
    expect(lanes?.getHeight()).toBeCloseTo(26 + 8 * 18);
    chart.setLanes(view(40));
    expect(lanes?.getHeight()).toBeCloseTo(360);
    expect((rsi?.stretch ?? 0) / (price?.stretch ?? 1)).toBe(share);

    const host = lanes?.getSeries()[0];
    chart.setLanes(null);
    chart.setIndicatorLines([own('rsi-1')]);
    expect(lwc.state.removed).toContain(host);
  });

  it('draws marker outputs as arrows on the main series and keeps them across chart types', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 4), { decimals: 2, hasVolume: true, resetView: true });
    const crosses = [null, 1, null, -1];
    const markers: IndicatorLine = {
      key: 'x-1:crosses',
      group: 'x-1',
      output: 'crosses',
      ownPane: false,
      plot: 'markers',
      values: crosses,
      color: '#089981',
      lineWidth: 2,
      visible: true,
      style: { up: '#00ff00', down: '#ff0000' },
      levels: [],
      levelFill: null,
      displayShift: 0,
    };
    const before = lwc.state.series.length;
    chart.setIndicatorLines([markers]);
    expect(lwc.state.series.length).toBe(before);
    const plugin = lwc.state.markerPlugins.at(-1);
    expect(plugin?.series).toMatchObject({ kind: 'Candlestick' });
    expect(plugin?.markers).toEqual([
      { time: '2026-01-02', position: 'belowBar', shape: 'arrowUp', color: '#00ff00' },
      { time: '2026-01-04', position: 'aboveBar', shape: 'arrowDown', color: '#ff0000' },
    ]);

    chart.setChartType('line');
    expect(plugin?.detached).toBe(true);
    const moved = lwc.state.markerPlugins.at(-1);
    expect(moved).not.toBe(plugin);
    expect(moved?.series).toMatchObject({ kind: 'Line' });
    expect(moved?.markers).toHaveLength(2);

    chart.setIndicatorLines([{ ...markers, visible: false }]);
    expect(moved?.markers).toEqual([]);

    // Strategy signals (P4 B0) join the indicator markers, in bar order, and survive a redraw.
    chart.setIndicatorLines([markers]);
    chart.setSignals([
      { index: 0, kind: 'short_entry' },
      { index: 3, kind: 'conflict' },
    ]);
    const shapes = () =>
      moved?.markers.map((m) => [(m as { time: string }).time, (m as { shape: string }).shape]);
    expect(shapes()).toEqual([
      ['2026-01-01', 'arrowDown'],
      ['2026-01-02', 'arrowUp'],
      ['2026-01-04', 'arrowDown'],
      ['2026-01-04', 'square'],
    ]);
    chart.setIndicatorLines([]);
    expect(shapes()).toEqual([
      ['2026-01-01', 'arrowDown'],
      ['2026-01-04', 'square'],
    ]);
    chart.setSignals([]);
    expect(moved?.markers).toEqual([]);
  });

  it('puts each own-pane indicator in its own pane with levels, and closes the pane on removal', () => {
    const observed = new Set<Element | null>();
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe(element: Element) {
          observed.add(element);
        }
        unobserve(element: Element) {
          observed.delete(element);
        }
        disconnect() {
          observed.clear();
        }
      },
    );
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const rsi: IndicatorLine = {
      ...EMA_LINE,
      key: 'rsi-1:rsi',
      group: 'rsi-1',
      output: 'rsi',
      ownPane: true,
      values: [null, 40, 60],
      levels: [70, 50, 30],
      levelFill: [30, 70],
    };
    const macd = (output: string, plot: IndicatorLine['plot']): IndicatorLine => ({
      ...EMA_LINE,
      key: `macd-1:${output}`,
      group: 'macd-1',
      output,
      ownPane: true,
      plot,
      values: [null, 1, -2],
      style: { up: 'U', up_weak: 'u', down: 'D', down_weak: 'd' },
    });
    chart.setIndicatorLines([rsi, macd('hist', 'histogram'), macd('macd', 'line')]);

    const [rsiSeries, hist, macdLine] = lwc.state.series.slice(-3);
    expect(rsiSeries?.pane.paneIndex()).toBe(1);
    expect(rsiSeries?.pane.stretch).toBe(0.3);
    expect(rsiSeries?.priceLines.map((l) => l.price)).toEqual([70, 50, 30]);
    expect(rsiSeries?.primitives).toHaveLength(1);
    chart.setIndicatorLines([
      { ...rsi, levelFill: null },
      macd('hist', 'histogram'),
      macd('macd', 'line'),
    ]);
    expect(rsiSeries?.primitives).toHaveLength(0);
    chart.setIndicatorLines([rsi, macd('hist', 'histogram'), macd('macd', 'line')]);
    expect(hist?.kind).toBe('Histogram');
    expect(hist?.pane.paneIndex()).toBe(2);
    expect(macdLine?.pane).toBe(hist?.pane);
    expect(hist?.setData).toHaveBeenCalledWith([
      { time: '2026-01-01' },
      { time: '2026-01-02', value: 1, color: 'u' },
      { time: '2026-01-03', value: -2, color: 'D' },
    ]);
    const rsiPane = rsiSeries?.pane.getHTMLElement();
    expect(observed.has(rsiPane ?? null)).toBe(true);

    // Removing the RSI closes its pane (no longer observed); the MACD pane moves up.
    chart.setIndicatorLines([macd('hist', 'histogram'), macd('macd', 'line')]);
    expect(lwc.state.removed).toContain(rsiSeries);
    expect(lwc.state.panes).toHaveLength(2);
    expect(hist?.pane.paneIndex()).toBe(1);
    expect(observed.has(rsiPane ?? null)).toBe(false);
    expect(observed.has(hist?.pane.getHTMLElement() ?? null)).toBe(true);
  });

  it('moves a pane legend when the chart shrinks, though its pane keeps its size (V-1)', () => {
    let resized: (() => void) | undefined;
    const observed = new Set<Element>();
    vi.stubGlobal(
      'ResizeObserver',
      class {
        constructor(callback: () => void) {
          resized = callback;
        }
        observe(element: Element) {
          observed.add(element);
        }
        unobserve(element: Element) {
          observed.delete(element);
        }
        disconnect() {
          observed.clear();
        }
      },
    );
    const container = document.createElement('div');
    const { engine: chart } = engine(container);
    expect(observed.has(container)).toBe(true);
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    chart.setIndicatorLines([
      { ...EMA_LINE, key: 'rsi-1:rsi', group: 'rsi-1', output: 'rsi', ownPane: true },
    ]);
    const element = lwc.state.panes[1]?.getHTMLElement();
    if (element == null) throw new Error('no RSI pane');
    let top = 600;
    vi.spyOn(element, 'getBoundingClientRect').mockImplementation(
      () => new DOMRect(0, top, 10, 90),
    );
    const tops: (number | undefined)[] = [];
    chart.onPaneLayout((layout) => tops.push(layout['rsi-1']));
    flushFrames();
    // The chart shrinks: the pane moves up, same height; the container's resize reports it.
    top = 420;
    resized?.();
    flushFrames();
    expect(tops.at(-1)).toBe(420);
  });

  it('shades between two lines and draws volume-scale lines on the volume histogram', () => {
    const { engine: chart } = engine();
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: true, resetView: true });
    const band = (output: string, style: Record<string, string>): IndicatorLine => ({
      ...EMA_LINE,
      key: `bb-1:${output}`,
      group: 'bb-1',
      output,
      values: [null, 1, 2],
      style,
    });
    chart.setIndicatorLines([
      band('upper', { fill_to: 'lower', fill: 'rgba(0, 0, 255, 0.1)' }),
      band('lower', {}),
      { ...EMA_LINE, key: 'v-1:ma', group: 'v-1', style: { price_scale: 'volume' } },
    ]);
    const [upper, lower, volumeMa] = lwc.state.series.slice(-3);
    expect(upper?.pane.paneIndex()).toBe(0);
    expect(upper?.primitives).toHaveLength(1);
    expect(lower?.primitives).toHaveLength(0);
    expect(volumeMa?.options).toMatchObject({ priceScaleId: 'volume' });
    expect(volumeMa?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ priceFormat: { type: 'volume' }, visible: true }),
    );

    // A symbol without volume hides lines on the volume scale, not the others.
    chart.setBars(BARS.slice(0, 3), { decimals: 2, hasVolume: false, resetView: false });
    chart.setIndicatorLines([
      band('upper', { fill_to: 'lower', fill: 'rgba(0, 0, 255, 0.1)' }),
      band('lower', {}),
      { ...EMA_LINE, key: 'v-1:ma', group: 'v-1', style: { price_scale: 'volume' } },
    ]);
    expect(volumeMa?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ visible: false }),
    );
    expect(upper?.applyOptions).toHaveBeenLastCalledWith(
      expect.objectContaining({ visible: true }),
    );
  });
});
