import { AlertLines } from '../chart/alertLines.ts';
import type { EquityMarks } from '../chart/equityLayer.ts';
import type { CostLine, EventMark } from '../chart/eventMarks.ts';
import type { ForecastView } from '../chart/forecastLayer.ts';
import { NO_PROFILES, type VolumeProfileView } from '../chart/volumeProfileLayer.ts';
import type { GapZone } from '../chart/gapLayer.ts';
import type { LaneView } from '../chart/laneLayer.ts';
import type { NewsMark, SignalMark } from '../chart/signalMarkers.ts';
import type { TradeBox } from '../chart/tradeLayer.ts';
import type { Cursor } from '../chart/cursorLayer.ts';
import type { CursorName } from '../store/cursorStore.ts';
import { atTick } from '../components/formatNumber.ts';
import type { Anchor, DrawingView, Point } from '../drawings/types.ts';
/**
 * Test double for chart/ChartEngine.ts (jsdom has no canvas). Use with
 * `vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'))`.
 */
import type { Bar } from '../api/bars.ts';
import type {
  ChartDisplay,
  ChartPointer,
  CompareBars,
  CrosshairListener,
  IndicatorLine,
  PaneLayout,
  PaneLayoutListener,
  PointerListener,
  ScaleOptions,
  SetBarsOptions,
  VisibleRangeListener,
} from '../chart/ChartEngine.ts';
import type { ChartType, LineSource } from '../chart/chartTypes.ts';
import type { LogicalRange } from '../chart/seriesData.ts';

export const engines: FakeChartEngine[] = [];

export class FakeChartEngine {
  readonly calls: { bars: readonly Bar[]; options: SetBarsOptions }[] = [];
  readonly chartTypes: ChartType[] = [];
  readonly scales: ScaleOptions[] = [];
  readonly ranges: LogicalRange[] = [];
  readonly lineCalls: (readonly IndicatorLine[])[] = [];
  disposed = false;
  private listener: CrosshairListener | null = null;
  // A set, as the engine's: the chart area and its navigator (UT8) both listen.
  private readonly rangeListeners = new Set<VisibleRangeListener>();
  private paneListener: PaneLayoutListener | null = null;

  constructor() {
    engines.push(this);
  }

  setBars(bars: readonly Bar[], options: SetBarsOptions): void {
    this.calls.push({ bars, options });
  }

  setIndicatorLines(lines: readonly IndicatorLine[]): void {
    this.lineCalls.push(lines);
  }

  /** Lines of the latest `setIndicatorLines` call. */
  get lines(): readonly IndicatorLine[] {
    return this.lineCalls.at(-1) ?? [];
  }

  setChartType(type: ChartType): void {
    this.chartTypes.push(type);
  }

  lineSource: LineSource = 'close';
  setLineSource(source: LineSource): void {
    this.lineSource = source;
  }

  setScale(options: ScaleOptions): void {
    this.scales.push(options);
  }

  stretches: Readonly<Record<string, number>> = {};

  visibleLogicalRange(): LogicalRange | null {
    return this.ranges.at(-1) ?? null;
  }

  paneStretches(): Record<string, number> {
    return { ...this.stretches };
  }

  setPaneStretches(stretches: Readonly<Record<string, number>>): void {
    this.stretches = { ...this.stretches, ...stretches };
  }

  setVisibleRange(range: LogicalRange): void {
    this.ranges.push(range);
  }

  onCrosshairMove(listener: CrosshairListener): () => void {
    this.listener = listener;
    return () => {
      this.listener = null;
    };
  }

  compare: readonly CompareBars[] = [];

  setCompare(compare: readonly CompareBars[]): void {
    this.compare = compare;
  }

  periods: readonly { values: readonly number[]; over: number }[] = [];

  setPeriods(periods: readonly { values: readonly number[]; over: number }[]): void {
    this.periods = periods;
  }

  shownCursors: readonly Cursor[] = [];
  dragCursor: (name: CursorName, time: Bar['time']) => void = () => undefined;
  readonly cursors = {
    set: (cursors: readonly Cursor[], onMoved: (name: CursorName, time: Bar['time']) => void) => {
      this.shownCursors = cursors;
      this.dragCursor = onMoved;
    },
  };

  pointerListener: PointerListener | null = null;
  clickListener: ((at: ChartPointer) => void) | null = null;

  onPointer(listener: PointerListener): () => void {
    this.pointerListener = listener;
    return () => {
      this.pointerListener = null;
    };
  }

  onClick(listener: (at: ChartPointer) => void): () => void {
    this.clickListener = listener;
    return () => {
      this.clickListener = null;
    };
  }

  onVisibleRangeChange(listener: VisibleRangeListener): () => void {
    this.rangeListeners.add(listener);
    return () => {
      this.rangeListeners.delete(listener);
    };
  }

  autoScaleListener: ((autoScale: boolean) => void) | null = null;
  scrolledToLatest = 0;

  onPaneLayout(listener: PaneLayoutListener): () => void {
    this.paneListener = listener;
    return () => {
      this.paneListener = null;
    };
  }

  onPlotResize(): () => void {
    return () => undefined;
  }

  onAutoScaleChange(listener: (autoScale: boolean) => void): () => void {
    this.autoScaleListener = listener;
    return () => {
      this.autoScaleListener = null;
    };
  }

  /** Simulate the user dragging (false) or double-clicking (true) the price axis. */
  emitAutoScale(autoScale: boolean): void {
    this.autoScaleListener?.(autoScale);
  }

  themes = 0;
  /** Last drawings shown, and the pan/zoom switch (drawing interaction). */
  drawingView: DrawingView | null = null;
  panZoom = true;
  private readonly host = document.createElement('div');

  element(): HTMLElement {
    return this.host;
  }

  /** 10 px per bar from x = 0 and 1 px per price unit down from y = 200 (bar times: 1, 2, 3…). */
  project(anchor: Anchor): Point | null {
    return { x: (anchor.time - 1) * 10, y: 200 - anchor.price };
  }

  unproject(point: Point): { anchor: Anchor; logical: number } | null {
    const logical = point.x / 10;
    return { anchor: { time: Math.round(logical + 1), price: 200 - point.y }, logical };
  }

  barAt(): undefined {
    return undefined;
  }

  priceToY(price: number): number {
    return 200 - price;
  }

  paneSize(): { width: number; height: number } {
    return { width: 800, height: 400 };
  }

  setPanZoom(enabled: boolean): void {
    this.panZoom = enabled;
  }

  setDrawings(view: DrawingView): void {
    this.drawingView = view;
  }

  gapZones: readonly GapZone[] = [];
  shownBar: number | null = null;

  replayPick: number | null = null;

  /** Bar under a pointer: one bar per 10 px from the left edge. */
  barIndexAtClientX(clientX: number): number | null {
    const bars = this.calls.at(-1)?.bars ?? [];
    return bars.length === 0 ? null : Math.min(Math.floor(clientX / 10), bars.length - 1);
  }

  setReplayPick(index: number | null): void {
    this.replayPick = index;
  }

  found: { bars: readonly number[]; at: number | undefined } = { bars: [], at: undefined };
  setFound(bars: readonly number[], at: number | undefined): void {
    this.found = { bars, at };
  }

  setGaps(zones: readonly GapZone[]): void {
    this.gapZones = zones;
  }

  profiles: VolumeProfileView = NO_PROFILES;

  setVolumeProfile(view: VolumeProfileView): void {
    this.profiles = view;
  }

  signals: readonly SignalMark[] = [];

  trades: readonly TradeBox[] = [];

  setSignals(marks: readonly SignalMark[]): void {
    this.signals = marks;
  }

  setTrades(boxes: readonly TradeBox[]): void {
    this.trades = boxes;
  }

  equity: EquityMarks | null = null;

  setEquity(marks: EquityMarks | null): void {
    this.equity = marks;
  }

  lanes: LaneView | null = null;

  setLanes(view: LaneView | null): void {
    this.lanes = view;
  }

  news: readonly NewsMark[] = [];

  setNews(marks: readonly NewsMark[]): void {
    this.news = marks;
  }

  eventMarks: readonly EventMark[] = [];

  setEventMarks(marks: readonly EventMark[]): void {
    this.eventMarks = marks;
  }

  costLines: readonly CostLine[] = [];

  setCostLines(lines: readonly CostLine[]): void {
    this.costLines = lines;
  }

  /** The real lines (no canvas in them), on this chart's plain scale. */
  readonly alertLines = new AlertLines({
    priceToY: (price) => this.priceToY(price),
    height: () => 400,
    priceAt: (y) => 200 - y,
    round: (price) => atTick(price, 2),
    text: String,
    colors: () => ({ line: '', background: '' }),
  });
  readonly grips = [this.alertLines];

  readonly markerClicks = new Set<(id: string) => void>();

  onMarkerClick(listener: (id: string) => void): () => void {
    this.markerClicks.add(listener);
    return () => {
      this.markerClicks.delete(listener);
    };
  }

  forecast: ForecastView | null = null;

  setForecast(view: ForecastView | null): void {
    this.forecast = view;
  }

  syncedCrosshair: number | null = null;

  setSyncedCrosshair(index: number | null): void {
    this.syncedCrosshair = index;
  }

  showBar(index: number): void {
    this.shownBar = index;
  }

  snapshot(): HTMLCanvasElement {
    return document.createElement('canvas');
  }

  display: ChartDisplay | null = null;

  setDisplay(display: ChartDisplay): void {
    this.display = display;
  }

  setTheme(): void {
    this.themes += 1;
  }

  resets = 0;

  timeLabelRefreshes = 0;
  refreshTimeLabels(): void {
    this.timeLabelRefreshes += 1;
  }

  resetView(): void {
    this.resets += 1;
  }

  priceAt(y: number): number | null {
    return y < 100 ? 200 - y : null;
  }

  scrollToLatest(): void {
    this.scrolledToLatest += 1;
  }

  dispose(): void {
    this.disposed = true;
  }

  /** Simulate the indicator panes being laid out with these tops. */
  layoutPanes(layout: PaneLayout): void {
    this.paneListener?.(layout);
  }

  /** Simulate the crosshair moving onto bar `index` (null = off the data). */
  hover(index: number | null): void {
    this.listener?.(index);
  }

  /** Simulate the user scrolling or zooming to `range`. */
  scrollTo(range: LogicalRange | null): void {
    for (const listener of this.rangeListeners) listener(range);
  }
}

/** The live (not disposed) engine; fails if there is none. */
export function liveEngine(): FakeChartEngine {
  const engine = engines.filter((e) => !e.disposed).at(-1);
  if (engine === undefined) throw new Error('No live chart engine');
  return engine;
}

export { FakeChartEngine as ChartEngine };
