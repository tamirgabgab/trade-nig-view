/**
 * ChartEngine: the only module that talks to lightweight-charts (v5). React components create one
 * per chart container and drive it through this small API; they never touch the library directly.
 */
import {
  AreaSeries,
  BarSeries,
  BaselineSeries,
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  createTextWatermark,
  type ITextWatermarkPluginApi,
  LineStyle,
  LineType,
  PriceScaleMode,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesPrimitive,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type LineWidth,
  type Logical,
  type LogicalRange as LwcLogicalRange,
  type MouseEventParams,
  type SeriesType,
  TickMarkType,
  type Time,
  type UTCTimestamp,
} from 'lightweight-charts';

import type { Bar } from '../api/bars.ts';
import type { OutputInfo } from '../api/indicators.ts';
import { chartTickLabel, chartTimeLabel } from '../components/formatClock.ts';
import { atTick, format as formatNumber } from '../components/formatNumber.ts';
import { AlertLines } from './alertLines.ts';
import { MAX_PERIODS } from './barsByTime.ts';
import { CursorLayer } from './cursorLayer.ts';
import { BandFill } from './bandFill.ts';
import { LeadTail } from './leadTail.ts';
import { drawsLine, type ChartType, type LineSource, type ScaleMode } from './chartTypes.ts';
import { rafLatest, type RafLatest } from './rafLatest.ts';
import {
  chartTimes,
  compareLine,
  crosshairIndex,
  fadeFrom,
  hasIntradayTimes,
  HOLLOW,
  initialRange,
  INITIAL_VISIBLE_BARS,
  RIGHT_OFFSET_BARS,
  prependedCount,
  paneDecimals,
  priceFormat,
  toCandles,
  toHistogram,
  toHollowCandles,
  toLine,
  toMarkers,
  toValueLine,
  toVolume,
  type CandlePoint,
  type ChartTime,
  type ColoredCandlePoint,
  type LogicalRange,
  type MarkerPoint,
  type MarkerSource,
} from './seriesData.ts';
import { logicalToTime, logicalToX, timeToLogical } from '../drawings/anchors.ts';
import { spanBetween, type Span } from '../drawings/measure.ts';
import { NO_DRAWINGS, type Anchor, type DrawingView, type Point } from '../drawings/types.ts';
import { DrawingLayer } from './drawingLayer.ts';
import { ForecastLayer, type ForecastView } from './forecastLayer.ts';
import { BackgroundLayer, backgroundRuns, outsideRuns } from './backgroundLayer.ts';
import { GapLayer, type GapZone } from './gapLayer.ts';
import { VolumeProfileLayer, type VolumeProfileView } from './volumeProfileLayer.ts';
import { EquityLayer, type EquityMarks } from './equityLayer.ts';
import { LaneLayer, LANES_BOTTOM, LANES_GROUP, type LaneView } from './laneLayer.ts';
import { ReplayLayer } from './replayLayer.ts';
import { readChartTheme, withAlpha, type ChartTheme } from './theme.ts';
import { newsSources, signalSources, type NewsMark, type SignalMark } from './signalMarkers.ts';
import { TradeLayer, tradeSources, type TradeBox } from './tradeLayer.ts';
import type { CostLine, EventMark } from './eventMarks.ts';
import { barSeconds } from './visibleRange.ts';
import { DISPLAY_TIME_ZONE } from './timeZone.ts';
import { dayStarts, SessionBreakLayer } from './sessionBreaks.ts';
import { barCloseAt, CountdownLayer, formatCountdown, type CountdownLabel } from './countdown.ts';
import type { Interval } from '../api/bars.ts';
import type { SymbolInfo } from '../api/market.ts';

/** An output's `style.line_style` (the registry's), as the library's line style. */
const LINE_STYLES: Record<string, LineStyle> = {
  dashed: LineStyle.Dashed,
  dotted: LineStyle.Dotted,
};

/** A `dots` line's point, in pixels: small, as TradingView's crosses. */
const DOT_RADIUS = 1.5;

/** A `format: 'fraction'` line's axis: 0.15 reads 15.00%. */
const FRACTION_FORMAT = {
  type: 'custom' as const,
  minMove: 0.0001,
  formatter: (value: number) => formatNumber(value, 'fraction'),
};

/** The lanes' pane (LK9) takes at most this much of the chart. */
const MAX_LANES_SHARE = 0.6;

/** The lines of the Equity compare gain pane (ES3a) share this group. */
export const EQUITY_GROUP = 'equity';

/** Price pane margins: the main series keeps the top, leaving room for volume below. */
const MAIN_MARGINS = { top: 0.08, bottom: 0.22 };
/** Volume uses the bottom 20% of the price pane, on its own hidden scale. */
const VOLUME_MARGINS = { top: 0.8, bottom: 0 };
const VOLUME_ALPHA = 0.35;
/** Quiet volume (the default): the bottom 15%, fainter, so price stays the hero. */
const QUIET_MAIN_MARGINS = { top: 0.08, bottom: 0.17 };
const QUIET_VOLUME_MARGINS = { top: 0.85, bottom: 0 };
const QUIET_VOLUME_ALPHA = 0.2;
/** Provisional bars (an Alpaca series' newest minutes, from Yahoo) are drawn this faint. */
const PROVISIONAL_ALPHA = 0.4;
/** Opacity of the shaded band between two levels (RSI 30–70). */
const LEVEL_FILL_ALPHA = 0.08;
const SEPARATOR_HOVER_ALPHA = 0.35;
const AREA_TOP_ALPHA = 0.28;
const AREA_BOTTOM_ALPHA = 0.02;
const VOLUME_SCALE_ID = 'volume';
/** The Ticker's band takes at most this share of a short price pane (ER1). */
const MAX_TAPE_SHARE = 0.2;
/** Height of an indicator pane relative to the price pane (stretch factor 1). */
const PANE_STRETCH = 0.3;
const LEVEL_ALPHA = 0.6;
/** Bars of room at most for an earlier period past the last bar (the rest is a scroll away). */
const PERIOD_ROOM = 30;

const SCALE_MODES: Record<ScaleMode, PriceScaleMode> = {
  normal: PriceScaleMode.Normal,
  log: PriceScaleMode.Logarithmic,
  percent: PriceScaleMode.Percentage,
  // The first visible bar is 100 (LP7): Compare's lines start together there.
  indexed: PriceScaleMode.IndexedTo100,
};

/** lightweight-charts brands timestamps; our display-zone seconds are exactly that number. */
function withTime<P extends { time: ChartTime }>(
  points: P[],
): (Omit<P, 'time'> & { time: Time })[] {
  return points.map((point) => ({
    ...point,
    time: typeof point.time === 'number' ? (point.time as UTCTimestamp) : point.time,
  }));
}

export interface SetBarsOptions {
  /** Decimal places its prices are shown with (Settings › Numbers may fix them). */
  decimals: number;
  /** The instrument's own (universe `decimals`): an alert dragged stops at its tick. */
  tick?: number;
  /** False for indices and forex, which have no meaningful volume. */
  hasVolume: boolean;
  /**
   * Jump to the latest bars (new symbol or interval); false keeps the user's viewport. When the
   * new bars are the old ones with older history in front, the viewport stays on the same bars.
   */
  resetView: boolean;
  /** IANA zone intraday bars are shown in (default: Israel time). */
  timeZone?: string;
  /** UTC seconds of the first provisional bar (drawn faded), or null when all are final. */
  provisionalFrom?: number | null;
  /** With the extended hours: each session's regular [open, close]; the bars outside are shaded. */
  regularHours?: readonly (readonly [number, number])[] | null;
}

export interface ScaleOptions {
  mode: ScaleMode;
  autoScale: boolean;
}

/**
 * One indicator output: a line or histogram over the price (or in the indicator's own pane), or
 * markers (arrows on the price bars: +1 = up arrow below the bar, -1 = down arrow above it, null =
 * none).
 */
export interface IndicatorLine {
  /** Stable id (instance uid + output name). */
  key: string;
  /** The indicator instance: the lines of an own-pane indicator share one pane. */
  group: string;
  /** Output name (a `fill_to` style names another output of the same group). */
  output: string;
  /** In its own pane below the price (an oscillator) instead of over the price. */
  ownPane: boolean;
  plot: OutputInfo['plot'];
  /** One value per bar given to `setBars` (null = no value, e.g. warm-up). */
  values: readonly (number | null)[];
  color: string;
  lineWidth: number;
  visible: boolean;
  /**
   * The backend output style: marker `up` / `down`, histogram `up` / `up_weak` / `down` /
   * `down_weak`, a fill (`fill_to` + `fill`), `price_scale: 'volume'`, `format: 'volume'`.
   */
  style: Readonly<Record<string, string>>;
  /** How its pane's axis writes a value, when it is no price of the symbol's (the Equity compare's
   *  money); another function writes the axis again (Hide amounts, QW5). */
  axis?: (value: number) => string;
  /** Bars the line is drawn to the left of its values' bars (markers only, e.g. pivots). */
  displayShift: number;
  /** Values drawn past the last bar, one per bar slot after it (Ichimoku's cloud ahead). */
  ahead?: readonly (number | null)[];
  /** Dashed horizontal levels of the indicator's pane (on its first line). */
  levels: readonly number[];
  /** Band between two levels shaded in the line's colour (on its first line), or null. */
  levelFill: readonly [number, number] | null;
}

/** Chart settings the engine applies (null colour = the theme's). */
export interface ChartDisplay {
  upColor: string | null;
  downColor: string | null;
  /** Terminal mode (ER6): a rising candle's body is empty (the Candles type; its outline stays). */
  hollowUp: boolean;
  lastPriceLine: boolean;
  volume: boolean;
  quietVolume: boolean;
  /** Axis and label text, px. */
  fontSize: number;
  /** Written large and faint behind the bars (e.g. "AAPL · 1D"); null: none. */
  watermark: string | null;
  /** A synthetic symbol: "Synthetic" is written on the chart whatever `watermark` says. */
  synthetic: boolean;
  /** Settings › Chart (DEF4): the grid's lines and the crosshair's horizontal line. */
  grid: 'both' | 'horizontal' | 'vertical' | 'off';
  crosshair: 'free' | 'close' | 'ohlc';
  /** Empty bars right of the last one, and the bars shown when a chart opens. */
  rightMargin: number;
  barsAtOpen: number;
  /** A dashed line before each day's first bar, the day in this zone; null: none. */
  sessionBreaks: string | null;
  /** The countdown to the last bar's close on this interval, by the symbol's hours; null: none. */
  countdown: Interval | null;
  market: Pick<
    SymbolInfo,
    'timezone' | 'sessionStart' | 'type' | 'cashHours' | 'fridayHours'
  > | null;
}

export const DEFAULT_DISPLAY: ChartDisplay = {
  upColor: null,
  downColor: null,
  hollowUp: false,
  lastPriceLine: true,
  volume: true,
  quietVolume: true,
  fontSize: 12,
  watermark: null,
  synthetic: false,
  grid: 'both',
  crosshair: 'free',
  rightMargin: RIGHT_OFFSET_BARS,
  barsAtOpen: INITIAL_VISIBLE_BARS,
  sessionBreaks: null,
  countdown: null,
  market: null,
};

const CROSSHAIR_MODES = {
  free: CrosshairMode.Normal,
  close: CrosshairMode.Magnet,
  ohlc: CrosshairMode.MagnetOHLC,
} as const;
/** The countdown's label sits this many font sizes under the last price's. */
const COUNTDOWN_GAP = 1.5;
const WATERMARK_ALPHA = 0.06;
const WATERMARK_SIZE = 96;
/** Smaller but stronger than the symbol's watermark: a synthetic series must not pass for a
 *  market one. */
const SYNTHETIC_ALPHA = 0.14;
const SYNTHETIC_SIZE = 40;
/** A watermark line never wider than this share of the chart (the replay's date is long, ER5). */
const WATERMARK_ROOM = 0.85;

/** Top of each own-pane indicator's pane (by group), in px from the top of the chart. */
export type PaneLayout = Readonly<Record<string, number>>;
export type PaneLayoutListener = (layout: PaneLayout) => void;

interface LineEntry {
  series: ISeriesApi<'Line'> | ISeriesApi<'Histogram'>;
  plot: OutputInfo['plot'];
  group: string;
  ownPane: boolean;
  values: readonly (number | null)[] | null;
  times: readonly ChartTime[] | null;
  style: Readonly<Record<string, string>> | null;
  levels: string;
  priceLines: IPriceLine[];
  fill: BandFill | null;
  /** The line's values past the last bar (ADR 0177), or null. */
  tail: LeadTail | null;
  levelFill: BandFill | null;
  levelFillKey: string;
}

/** The chart options that come from the theme (applied again when it changes). */
function themeOptions(theme: ChartTheme) {
  return {
    layout: {
      // Transparent: the chart backdrop (colour, pulse, watermark, image) is drawn behind it.
      background: { type: ColorType.Solid, color: 'transparent' },
      textColor: theme.textMuted,
      fontFamily: theme.fontFamily,
      // Pane separators: a hairline that lights up on hover, to show the panes can be resized.
      panes: {
        enableResize: true,
        separatorColor: theme.border,
        separatorHoverColor: withAlpha(theme.line, SEPARATOR_HOVER_ALPHA),
      },
    },
    grid: { vertLines: { color: theme.grid }, horzLines: { color: theme.grid } },
    crosshair: {
      vertLine: { color: theme.crosshair, labelBackgroundColor: theme.labelBackground },
      horzLine: { color: theme.crosshair, labelBackgroundColor: theme.labelBackground },
    },
    rightPriceScale: { borderColor: theme.border },
    timeScale: { borderColor: theme.border },
  };
}

/** A line's values with those past the last bar after them (a fill reaches into the future). */
function withAhead(line: IndicatorLine): readonly (number | null)[] {
  return line.ahead === undefined || line.ahead.length === 0
    ? line.values
    : [...line.values, ...line.ahead];
}

function toLineWidth(width: number): LineWidth {
  return Math.min(Math.max(Math.round(width), 1), 4) as LineWidth;
}

export type CrosshairListener = (index: number | null) => void;
/** A compared symbol and its bars (same interval and adjustment as the chart). */
export interface CompareBars {
  symbol: string;
  bars: readonly Bar[];
}
/** A pointer position on the price pane: logical bar index, price, and px from the chart's top-left. */
export interface ChartPointer {
  logical: number;
  price: number;
  x: number;
  y: number;
}
export type PointerListener = (at: ChartPointer | null) => void;
export type VisibleRangeListener = (range: LogicalRange | null) => void;

/** A time-of-day tick by Settings › Dates & time's clock; the year, month and day ticks stay the
 *  chart's own short labels (DEF2). */
function tickLabel(time: Time, type: TickMarkType): string | null {
  const seconds = type === TickMarkType.TimeWithSeconds;
  return chartTickLabel(time, type === TickMarkType.Time || seconds, seconds);
}

export class ChartEngine {
  private readonly chart: IChartApi;
  private main: ISeriesApi<SeriesType>;
  /** The main series' `priceLineColor` as last applied ('' = the last bar's own). */
  private priceLineColor = '';
  private readonly volume: ISeriesApi<'Histogram'>;
  private theme: ChartTheme;
  /** The light/dark theme before the user's candle colours are applied. */
  private baseTheme: ChartTheme;
  private display: ChartDisplay = DEFAULT_DISPLAY;
  private watermark: ITextWatermarkPluginApi<Time> | null = null;
  /** The chart's width the watermark was sized for, and the context that measures its text. */
  private watermarkWidth = 0;
  private measure: CanvasRenderingContext2D | null | undefined;
  private readonly listeners = new Set<CrosshairListener>();
  private readonly rangeListeners = new Set<VisibleRangeListener>();
  private readonly hover: RafLatest<number | null>;
  private readonly pointerListeners = new Set<PointerListener>();
  private readonly clickListeners = new Set<(at: ChartPointer) => void>();
  private chartType: ChartType = 'candles';
  private lineSource: LineSource = 'close';
  private bars: readonly Bar[] = [];
  /** Bar open times in UTC epoch seconds (drawing anchors map onto them). */
  private barTimes: number[] = [];
  /** Index of the first provisional bar (`bars.length` when there is none). */
  private provisionalIndex = 0;
  /** With the extended hours: the regular sessions; the bars outside them are shaded. */
  private regularHours: readonly (readonly [number, number])[] | null = null;
  private readonly drawingLayer = new DrawingLayer(
    (anchor) => this.project(anchor),
    () => ({
      background: this.theme.background,
      priceToY: (price) => this.priceToY(price),
      decimals: this.decimals,
      span: (a, b) => this.span(a, b),
      up: this.theme.up,
      down: this.theme.down,
    }),
  );
  /** A fractional index's x (bands start and end half a bar outside their bars). */
  private readonly bandX = (index: number) =>
    logicalToX(index, (i) => this.chart.timeScale().logicalToCoordinate(i as Logical));
  private readonly backgroundLayer = new BackgroundLayer(this.bandX);
  private readonly foundLayer = new BackgroundLayer(this.bandX);
  /** The active price alerts' lines (QW3): `set` draws them and hears a drag's end. */
  readonly alertLines = new AlertLines({
    priceToY: (price) => this.priceToY(price),
    height: () => this.paneSize().height,
    priceAt: (y) => this.priceAt(y),
    round: (price) => atTick(price, this.tick),
    text: (price) => formatNumber(price, 'price', { decimals: this.decimals }),
    colors: () => ({ line: this.theme.warning, background: this.theme.background }),
  });
  /** The cursors A and B (WV2), over every pane. */
  readonly cursors = new CursorLayer({
    indexToX: (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    barAt: (x) => this.barAtX(x),
    timeAt: (index) => this.bars[index]?.time,
    colors: () => ({ line: this.theme.text, background: this.theme.background }),
    font: () => this.theme.fontFamily,
  });
  /** What the drawings' manager drags where no drawing is, first come first. */
  readonly grips = [this.cursors, this.alertLines];
  private readonly cursorPanes = new WeakSet<object>();
  /** The earlier periods over the chart (WV2): each up to the last bar, and past it. */
  private readonly periodLines = Array.from({ length: MAX_PERIODS }, () => ({
    line: new LeadTail(),
    ahead: new LeadTail(),
  }));
  private periodsAhead = 0;
  /** Session breaks (DEF4): a dashed line before each day's first bar. */
  private readonly breakLayer = new SessionBreakLayer(
    (index) => logicalToX(index, (i) => this.chart.timeScale().logicalToCoordinate(i as Logical)),
    () => this.theme.grid,
  );
  /** The countdown to the last bar's close (DEF4), on the price axis. */
  private readonly countdownLayer = new CountdownLayer(() => this.countdownLabel());
  private countdownTimer: ReturnType<typeof setInterval> | null = null;
  /** The extended hours' shading (bars outside the regular sessions), apart from indicators'. */
  private readonly sessionLayer = new BackgroundLayer((index) =>
    logicalToX(index, (i) => this.chart.timeScale().logicalToCoordinate(i as Logical)),
  );
  private readonly gapLayer = new GapLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    (price) => this.priceToY(price),
    () => ({ up: this.theme.up, down: this.theme.down, filled: this.theme.textMuted }),
  );
  /** Volume profiles (SA1): the visible range's, each session's and the drawings'. */
  private readonly profileLayer = new VolumeProfileLayer(
    () => this.bars,
    () => this.barTimes,
    () => this.chart.timeScale().getVisibleLogicalRange(),
    (index) => logicalToX(index, (i) => this.chart.timeScale().logicalToCoordinate(i as Logical)),
    (price) => this.priceToY(price),
    () => ({ up: this.theme.up, down: this.theme.down, line: this.theme.text }),
  );
  private readonly tradeLayer = new TradeLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    (price) => this.priceToY(price),
    () => ({ up: this.theme.up, down: this.theme.down }),
  );
  private tradeBoxes: readonly TradeBox[] = [];
  /** Bars a forecast draws past the last one (the right margin makes room for them). */
  private forecastAhead = 0;
  private readonly forecastLayer = new ForecastLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    (price) => this.priceToY(price),
    () => ({
      up: this.theme.up,
      down: this.theme.down,
      fan: this.theme.line,
      dotRing: this.theme.background,
      band: (band) =>
        band === null
          ? this.theme.bandOut
          : { 50: this.theme.band50, 80: this.theme.band80, 95: this.theme.band95 }[band],
    }),
  );
  private readonly equityLayer = new EquityLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    (price) => this.priceToY(price),
    () => ({ text: this.theme.text, accent: this.theme.line }),
  );
  /** The Equity compare dates in its gain pane, on the pane's first line (`EQUITY_GROUP`). */
  private readonly equityPaneLayer = new EquityLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    () => null,
    () => ({ text: this.theme.text, accent: this.theme.line }),
    false,
  );
  /** The Logic analyzer's lanes (LK9), on the empty line that holds their pane. */
  private readonly laneLayer = new LaneLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    () => ({
      rule: this.theme.line,
      wave: this.theme.wave,
      undecided: this.theme.error,
      text: this.theme.text,
      warning: this.theme.warning,
      font: this.theme.fontFamily,
    }),
  );
  /** What the lanes' pane was fitted to (its rows, the chart's height, the panes). */
  private lanesFit = '';
  /** The line each pane layer sits on. */
  private readonly hosts = new Map<ISeriesPrimitive, ISeriesApi<SeriesType>>();
  /** What the two layers show, put back after a snapshot. */
  private drawingView: DrawingView = NO_DRAWINGS;
  private replayPick: number | null = null;
  private readonly replayLayer = new ReplayLayer(
    (index) => this.chart.timeScale().logicalToCoordinate(index as Logical),
    () => ({ background: this.theme.background, accent: this.theme.line }),
  );
  private lastLines: readonly IndicatorLine[] = [];
  /** Pane heights to give own-pane indicators (by group) when their pane is created. */
  private stretches = new Map<string, number>();
  private times: ChartTime[] = [];
  private indicatorMarkers: readonly MarkerSource[] = [];
  private signalMarks: readonly SignalMark[] = [];
  private newsMarks: readonly NewsMark[] = [];
  private eventMarks: readonly EventMark[] = [];
  private costLines: readonly CostLine[] = [];
  private costPriceLines: IPriceLine[] = [];
  private readonly markerClickListeners = new Set<(id: string) => void>();
  private timeZone = DISPLAY_TIME_ZONE;
  /** Compare: other symbols' bars, drawn as lines (on the % scale) in this order. */
  private compareBars: readonly CompareBars[] = [];
  /** The Baseline chart's level now (null: not set for these bars). */
  private baseValue: number | null = null;
  private readonly compareSeries = new Map<string, ISeriesApi<'Line'>>();
  private decimals = 2;
  private tick = 2;
  private readonly lines = new Map<string, LineEntry>();
  private markerData: SeriesMarker<Time>[] = [];
  private markers: ISeriesMarkersPluginApi<Time> | null = null;
  private readonly container: HTMLElement;
  private readonly paneListeners = new Set<PaneLayoutListener>();
  /** CSS px kept free at the bottom of the price pane for the Ticker background (ER1). */
  private tapeBand = 0;
  /** The margins last applied (quiet volume and the band's share), so a resize repeats none. */
  private margins = 'true/0';
  /** Removed: a backdrop's late cleanup (React's children after their parent) changes nothing. */
  private disposed = false;
  private paneLayout: PaneLayout = {};
  private readonly paneObserver: ResizeObserver | null;
  private layoutFrame = 0;
  private hasVolume = true;
  private autoScale = true;
  /** Another chart's crosshair is shown (G9): no horizontal line meanwhile. */
  private synced = false;
  private readonly autoScaleListeners = new Set<(autoScale: boolean) => void>();

  private readonly checkAutoScale = (): void => {
    const autoScale = this.chart.priceScale('right').options().autoScale;
    if (autoScale === this.autoScale) return;
    this.autoScale = autoScale;
    for (const listener of this.autoScaleListeners) listener(autoScale);
  };

  constructor(container: HTMLElement, theme: ChartTheme = readChartTheme()) {
    this.theme = theme;
    this.baseTheme = theme;
    this.container = container;
    const colors = themeOptions(theme);
    this.chart = createChart(container, {
      ...colors,
      autoSize: true,
      layout: {
        ...colors.layout,
        fontSize: 12,
        // The licence's attribution and link are in Settings › About and the bottom bar (ADR 0101).
        attributionLogo: false,
      },
      localization: { locale: 'en-US', timeFormatter: chartTimeLabel },
      crosshair: { ...colors.crosshair, mode: CrosshairMode.Normal },
      // The default display: quiet volume (setDisplay switches the margins).
      rightPriceScale: { ...colors.rightPriceScale, scaleMargins: QUIET_MAIN_MARGINS },
      timeScale: {
        ...colors.timeScale,
        rightOffset: RIGHT_OFFSET_BARS,
        secondsVisible: false,
        tickMarkFormatter: tickLabel,
      },
    });

    this.volume = this.chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: VOLUME_SCALE_ID,
      lastValueVisible: false,
      priceLineVisible: false,
    });
    this.chart.priceScale(VOLUME_SCALE_ID).applyOptions({ scaleMargins: QUIET_VOLUME_MARGINS });
    this.main = this.createMainSeries(this.chartType);
    this.main.attachPrimitive(this.sessionLayer);
    this.main.attachPrimitive(this.breakLayer);
    this.main.attachPrimitive(this.countdownLayer);
    this.main.attachPrimitive(this.backgroundLayer);
    this.main.attachPrimitive(this.foundLayer);
    this.main.attachPrimitive(this.gapLayer);
    this.main.attachPrimitive(this.profileLayer);
    this.main.attachPrimitive(this.tradeLayer);
    this.main.attachPrimitive(this.alertLines);
    this.main.attachPrimitive(this.drawingLayer);
    this.main.attachPrimitive(this.forecastLayer);
    this.main.attachPrimitive(this.equityLayer);
    this.main.attachPrimitive(this.replayLayer);
    this.attachPeriods();
    this.attachCursors();

    this.hover = rafLatest((index) => {
      for (const listener of this.listeners) listener(index);
    });
    this.chart.subscribeCrosshairMove(this.handleCrosshairMove);
    this.chart.subscribeClick(this.handleClick);
    this.chart.timeScale().subscribeVisibleLogicalRangeChange(this.handleRangeChange);
    // Pane resizes (window, separator drags, panes added or removed) move the pane legends. The
    // container too: a pane can move without changing its size (the panes are table rows, whose
    // resizes the observer misses when the whole chart shrinks).
    this.paneObserver =
      typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(this.schedulePaneLayout);
    this.paneObserver?.observe(container);
    // Dragging the price axis turns auto-fit off and a double-click on it turns it back on (both
    // inside the library); report it so the "auto" toggle follows.
    // pointerup on the window: the drag may end outside the chart.
    window.addEventListener('pointerup', this.checkAutoScale);
    container.addEventListener('dblclick', this.checkAutoScale);
  }

  /** Replace the displayed bars (oldest first, as the API returns them). */
  setBars(
    bars: readonly Bar[],
    {
      decimals,
      tick = decimals,
      hasVolume,
      resetView,
      timeZone = DISPLAY_TIME_ZONE,
      provisionalFrom = null,
      regularHours = null,
    }: SetBarsOptions,
  ): void {
    const shift = resetView ? 0 : prependedCount(this.bars, bars);
    const before = shift > 0 ? this.chart.timeScale().getVisibleLogicalRange() : null;

    this.bars = bars;
    this.barTimes = bars.map((bar) => barSeconds(bar.time));
    const provisional =
      provisionalFrom === null ? -1 : this.barTimes.findIndex((t) => t >= provisionalFrom);
    this.provisionalIndex = provisional === -1 ? bars.length : provisional;
    this.regularHours = regularHours;
    this.renderSessions();
    this.renderBreaks();
    this.decimals = decimals;
    this.tick = tick;
    this.hasVolume = hasVolume;
    this.times = chartTimes(bars, timeZone);
    this.timeZone = timeZone;
    // Intraday bars need the time of day on the axis; daily and longer bars show dates only.
    // Bars to the second need the seconds on the axis (any two under a minute apart: a thin
    // symbol's first bars can be minutes apart).
    const times = this.barTimes;
    const seconds = times.some((t, i) => {
      const step = t - (times[i - 1] ?? -Infinity);
      return step > 0 && step < 60;
    });
    this.chart.applyOptions({
      timeScale: { timeVisible: hasIntradayTimes(bars), secondsVisible: seconds },
    });
    this.renderMain();

    this.volume.applyOptions({ visible: hasVolume && this.display.volume });
    this.renderVolume();
    this.renderCompare();

    if (before !== null) {
      // Older bars were prepended: every bar index moved right by `shift`; keep the same bars.
      this.chart
        .timeScale()
        .setVisibleLogicalRange({ from: before.from + shift, to: before.to + shift });
    } else if (resetView && bars.length > 0) {
      this.chart.timeScale().setVisibleLogicalRange(this.openingRange());
    }
  }

  /**
   * Show exactly these indicator lines (others are removed, with their panes when empty). Call
   * after `setBars`: values are matched to the current bars by index. Data is only re-sent when
   * values, bars or colours changed.
   */
  setIndicatorLines(all: readonly IndicatorLine[]): void {
    this.lastLines = all;
    const lines = all.filter((line) => line.plot !== 'markers' && line.plot !== 'background');
    this.backgroundLayer.set(
      all
        .filter((line) => line.plot === 'background' && line.visible)
        .flatMap((line) =>
          backgroundRuns(line.values, line.style.up ?? line.color, line.style.down ?? line.color),
        ),
    );
    this.setMarkers(
      all
        .filter((line) => line.plot === 'markers' && line.visible)
        .map((line) => ({
          values: line.values,
          color: line.color,
          upColor: line.style.up,
          downColor: line.style.down,
          shape: line.style.shape === 'circle' ? ('circle' as const) : undefined,
          position: markerPosition(line.style.position),
          shift: line.displayShift,
        })),
    );
    const keep = new Map(lines.map((line) => [line.key, line]));
    const left: HTMLElement[] = [];
    for (const [key, entry] of this.lines) {
      const line = keep.get(key);
      if (line !== undefined && line.plot === entry.plot && line.ownPane === entry.ownPane)
        continue;
      const element = entry.ownPane ? entry.series.getPane().getHTMLElement() : null;
      if (element !== null) left.push(element);
      this.chart.removeSeries(entry.series);
      this.lines.delete(key);
    }
    this.removeEmptyPanes();
    const panes = new Set(this.chart.panes().map((pane) => pane.getHTMLElement()));
    for (const element of left) if (!panes.has(element)) this.paneObserver?.unobserve(element);

    // A pane's levels are on its first line: its other lines take the same digits.
    const levels = new Map(
      lines.filter((l) => l.levels.length > 0).map((l) => [l.group, l.levels]),
    );
    for (const line of lines) {
      const entry = this.lines.get(line.key) ?? this.addLine(line);
      const volumeScale = line.style.price_scale === 'volume';
      const format =
        volumeScale || line.style.format === 'volume'
          ? { type: 'volume' as const }
          : line.style.format === 'fraction'
            ? FRACTION_FORMAT
            : line.axis !== undefined
              ? { type: 'custom' as const, minMove: 0.01, formatter: line.axis }
              : {
                  type: 'price' as const,
                  ...priceFormat(
                    line.ownPane
                      ? paneDecimals(levels.get(line.group) ?? [], this.decimals)
                      : this.decimals,
                  ),
                };
      entry.series.applyOptions({
        color: line.color,
        // A volume-scale line has nothing to follow on a symbol without volume (forex, indices);
        // a `display` output is not drawn (a fill's edge, a legend-only value).
        visible:
          line.visible && (this.hasVolume || !volumeScale) && line.style.display === undefined,
        priceFormat: format,
        ...(line.plot === 'histogram'
          ? {}
          : {
              lineWidth: toLineWidth(line.lineWidth),
              lineType: line.style.line_type === 'step' ? LineType.WithSteps : LineType.Simple,
              lineStyle: LINE_STYLES[line.style.line_style ?? ''] ?? LineStyle.Solid,
              // `dots` (Parabolic SAR, ADR 0177): a point on each bar, no line between them.
              lineVisible: line.style.line_style !== 'dots',
              pointMarkersVisible: line.style.line_style === 'dots',
              ...(line.style.line_style === 'dots' ? { pointMarkersRadius: DOT_RADIUS } : {}),
            }),
      });
      if (
        entry.values !== line.values ||
        entry.times !== this.times ||
        entry.style !== line.style
      ) {
        entry.series.setData(
          withTime(
            line.plot === 'histogram'
              ? toHistogram(line.values, this.times, {
                  up: line.style.up ?? line.color,
                  upWeak: line.style.up_weak ?? line.color,
                  down: line.style.down ?? line.color,
                  downWeak: line.style.down_weak ?? line.color,
                })
              : toValueLine(line.values, this.times),
          ),
        );
        entry.values = line.values;
        entry.times = this.times;
        entry.style = line.style;
      }
      this.setLevels(entry, line.levels);
      this.setLevelFill(entry, line);
      this.setTail(entry, line);
    }

    for (const line of lines) {
      const entry = this.lines.get(line.key);
      const target = line.style.fill_to;
      if (entry === undefined || target === undefined) continue;
      if (entry.fill === null) {
        entry.fill = new BandFill();
        entry.series.attachPrimitive(entry.fill);
      }
      const other = keep.get(`${line.group}:${target}`);
      entry.fill.set(
        withAhead(line),
        other === undefined ? [] : withAhead(other),
        line.style.fill ?? line.color,
        line.visible,
        line.style.fill_down ?? null,
      );
    }
    this.hostLayer(this.equityPaneLayer, EQUITY_GROUP, lines);
    this.hostLayer(this.laneLayer, LANES_GROUP, lines);
    this.fitLanes();
    this.schedulePaneLayout();
  }

  /**
   * Call `listener` with the top of every indicator pane whenever the panes move. Returns an
   * unsubscribe function.
   */
  onPaneLayout(listener: PaneLayoutListener): () => void {
    this.paneListeners.add(listener);
    listener(this.paneLayout);
    return () => {
      this.paneListeners.delete(listener);
    };
  }

  /**
   * Call `listener` whenever the plot's size changes, as the price scale widens for longer prices
   * too. Returns an unsubscribe function.
   */
  onPlotResize(listener: () => void): () => void {
    this.chart.timeScale().subscribeSizeChange(listener);
    return () => {
      if (!this.disposed) this.chart.timeScale().unsubscribeSizeChange(listener);
    };
  }

  /** Keep `layer` on the first line of its `group` (off without one). */
  private hostLayer(layer: ISeriesPrimitive, group: string, lines: readonly IndicatorLine[]): void {
    const line = lines.find((l) => l.group === group);
    const series = line === undefined ? undefined : this.lines.get(line.key)?.series;
    const host = this.hosts.get(layer);
    if (series === host) return;
    // A removed series drops its primitives with it.
    if (host !== undefined && [...this.lines.values()].some((e) => e.series === host)) {
      host.detachPrimitive(layer);
    }
    if (series === undefined) this.hosts.delete(layer);
    else {
      series.attachPrimitive(layer);
      this.hosts.set(layer, series);
    }
  }

  /** The Logic analyzer's lanes over the current bars (null: none), LK9. */
  setLanes(view: LaneView | null): void {
    this.laneLayer.set(view);
    this.fitLanes();
  }

  /** Give the lanes' pane the height of its rows, the other panes keeping their proportions; again
   *  only when the rows, the panes or the chart's height change: a dragged pane stays. */
  private fitLanes(): void {
    const pane = this.hosts.get(this.laneLayer)?.getPane();
    if (pane === undefined) {
      this.lanesFit = '';
      return;
    }
    const panes = this.chart.panes();
    const total = panes.reduce((sum, p) => sum + p.getHeight(), 0);
    const fit = [this.laneLayer.height, this.container.clientHeight, panes.length].join('/');
    if (total === 0 || this.laneLayer.height === 0 || fit === this.lanesFit) return;
    this.lanesFit = fit;
    const height = Math.min(this.laneLayer.height, total * MAX_LANES_SHARE);
    const others = panes
      .filter((p) => p.paneIndex() !== pane.paneIndex())
      .reduce((sum, p) => sum + p.getStretchFactor(), 0);
    pane.setStretchFactor((others * height) / (total - height));
    // The library lays the panes out in its next frame: read their tops after it.
    cancelAnimationFrame(this.layoutFrame);
    this.layoutFrame = 0;
    this.schedulePaneLayout();
  }

  /** The values past the last bar (`ahead`), drawn from the last bar's value on (ADR 0177). */
  private setTail(entry: LineEntry, line: IndicatorLine): void {
    const ahead = line.ahead ?? [];
    if (ahead.length === 0 || line.plot !== 'line') {
      entry.tail?.set([], 0, line.color, line.lineWidth, undefined, false);
      return;
    }
    if (entry.tail === null) {
      entry.tail = new LeadTail();
      entry.series.attachPrimitive(entry.tail);
    }
    const last = line.values.length - 1;
    entry.tail.set(
      [line.values[last] ?? null, ...ahead],
      last,
      line.color,
      line.lineWidth,
      line.style.line_style,
      line.visible && line.style.display === undefined,
    );
  }

  private addLine(line: IndicatorLine): LineEntry {
    const sibling = line.ownPane
      ? [...this.lines.values()].find((e) => e.ownPane && e.group === line.group)
      : undefined;
    const pane = !line.ownPane
      ? 0
      : (sibling?.series.getPane().paneIndex() ?? this.chart.panes().length);
    const options = {
      priceLineVisible: false,
      lastValueVisible: true,
      ...(line.style.price_scale === 'volume' ? { priceScaleId: VOLUME_SCALE_ID } : {}),
    };
    const series =
      line.plot === 'histogram'
        ? this.chart.addSeries(HistogramSeries, options, pane)
        : this.chart.addSeries(
            LineSeries,
            {
              ...options,
              crosshairMarkerRadius: 3,
              crosshairMarkerBorderColor: this.theme.background,
            },
            pane,
          );
    if (line.ownPane && sibling === undefined) {
      series.getPane().setStretchFactor(this.stretches.get(line.group) ?? PANE_STRETCH);
      const element = series.getPane().getHTMLElement();
      if (element !== null) this.paneObserver?.observe(element);
    }
    const entry: LineEntry = {
      series,
      plot: line.plot,
      group: line.group,
      ownPane: line.ownPane,
      values: null,
      times: null,
      style: null,
      levels: '',
      priceLines: [],
      fill: null,
      tail: null,
      levelFill: null,
      levelFillKey: '',
    };
    this.lines.set(line.key, entry);
    return entry;
  }

  private setLevels(entry: LineEntry, levels: readonly number[]): void {
    const key = levels.join(',');
    if (key === entry.levels) return;
    for (const priceLine of entry.priceLines) entry.series.removePriceLine(priceLine);
    entry.priceLines = levels.map((price) =>
      entry.series.createPriceLine({
        price,
        color: withAlpha(this.theme.textMuted, LEVEL_ALPHA),
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: false,
      }),
    );
    entry.levels = key;
  }

  /** Shade the band between two levels (RSI 30–70) behind the line, across the loaded bars. */
  private setLevelFill(entry: LineEntry, line: IndicatorLine): void {
    const band = line.levelFill;
    const key =
      band === null
        ? ''
        : `${band.join(',')}|${String(this.times.length)}|${line.color}|${String(line.visible)}`;
    if (key === entry.levelFillKey) return;
    entry.levelFillKey = key;
    if (band === null) {
      if (entry.levelFill !== null) entry.series.detachPrimitive(entry.levelFill);
      entry.levelFill = null;
      return;
    }
    if (entry.levelFill === null) {
      entry.levelFill = new BandFill();
      entry.series.attachPrimitive(entry.levelFill);
    }
    const [low, high] = band;
    entry.levelFill.set(
      this.times.map(() => high),
      this.times.map(() => low),
      withAlpha(line.color, LEVEL_FILL_ALPHA),
      line.visible,
    );
  }

  /** Indicator panes left without series (their indicator was removed) are closed. */
  private removeEmptyPanes(): void {
    const panes = this.chart.panes();
    for (let i = panes.length - 1; i > 0; i--) {
      if (panes[i]?.getSeries().length === 0) this.chart.removePane(i);
    }
  }

  private readonly schedulePaneLayout = (): void => {
    if (this.layoutFrame !== 0) return;
    this.layoutFrame = requestAnimationFrame(() => {
      this.layoutFrame = 0;
      this.emitPaneLayout();
    });
  };

  private attachPeriods(): void {
    for (const { line, ahead } of this.periodLines) {
      this.main.attachPrimitive(line);
      this.main.attachPrimitive(ahead);
    }
  }

  /** The cursors on each pane that has not got them yet; a removed pane takes its own along. */
  private attachCursors(): void {
    this.chart.panes().forEach((pane, i) => {
      if (this.cursorPanes.has(pane)) return;
      this.cursorPanes.add(pane);
      pane.attachPrimitive(this.cursors.pane(i === 0));
    });
  }

  private emitPaneLayout(): void {
    this.attachCursors();
    this.fitLanes(); // the chart's height may have changed
    this.applyMargins(); // the Ticker's band keeps its px
    if (this.watermark !== null && this.container.clientWidth !== this.watermarkWidth) {
      this.renderWatermark(); // its width too: the watermark fits it
    }
    const origin = this.container.getBoundingClientRect().top;
    const layout: Record<string, number> = {};
    for (const entry of this.lines.values()) {
      if (!entry.ownPane || entry.group in layout) continue;
      const element = entry.series.getPane().getHTMLElement();
      if (element === null) continue;
      const { top, bottom } = element.getBoundingClientRect();
      layout[entry.group] = top - origin;
      if (entry.group === LANES_GROUP) layout[LANES_BOTTOM] = bottom - origin;
    }
    const same =
      Object.keys(layout).length === Object.keys(this.paneLayout).length &&
      Object.entries(layout).every(([group, top]) => this.paneLayout[group] === top);
    if (same) return;
    this.paneLayout = layout;
    for (const listener of this.paneListeners) listener(layout);
  }

  /** Marker outputs sit on the main series, so they follow the candles' highs and lows. */
  private setMarkers(lines: readonly MarkerSource[]): void {
    this.indicatorMarkers = lines;
    const signals = signalSources(this.signalMarks, this.times.length, this.theme);
    const trades = tradeSources(this.tradeBoxes, this.times.length, this.theme);
    const news = newsSources(this.newsMarks, this.times.length, this.theme.textMuted);
    const points = toMarkers([...lines, ...signals, ...trades, ...news], this.times);
    // The calendar's events and your trades (LP2) join the same list, in time order.
    const events = this.eventMarks.flatMap(({ index, tone, ...mark }): MarkerPoint[] => {
      const time = this.times[index];
      return time === undefined ? [] : [{ ...mark, time, color: this.theme[tone] }];
    });
    if (events.length > 0) {
      const order = new Map(this.times.map((t, i) => [t, i]));
      points.push(...events);
      points.sort((a, b) => (order.get(a.time) ?? 0) - (order.get(b.time) ?? 0));
    }
    // A fill's marker (atPriceMiddle) always carries its price: the library's union holds.
    this.markerData = withTime(points) as SeriesMarker<Time>[];
    this.renderMarkers();
  }

  /** Each real account's average cost of the symbol as a dotted line with its name on the price
   *  axis (XY16); [] removes them. Kept across a change of chart type or theme. */
  setCostLines(lines: readonly CostLine[]): void {
    this.costLines = lines;
    for (const line of this.costPriceLines) this.main.removePriceLine(line);
    this.renderCostLines();
  }

  private renderCostLines(): void {
    this.costPriceLines = this.costLines.map((line) =>
      this.main.createPriceLine({
        price: line.price,
        title: line.title,
        color: this.theme.compare2,
        lineWidth: 1,
        lineStyle: LineStyle.Dotted,
        axisLabelVisible: true,
      }),
    );
  }

  /** The calendar's events and your trades as markers (LP2), by bar index; [] removes them. A
   *  click on one reports its `id` to `onMarkerClick` (and places no drawing). */
  setEventMarks(marks: readonly EventMark[]): void {
    this.eventMarks = marks;
    this.setMarkers(this.indicatorMarkers);
  }

  onMarkerClick(listener: (id: string) => void): () => void {
    this.markerClickListeners.add(listener);
    return () => {
      this.markerClickListeners.delete(listener);
    };
  }

  /** Mark where a strategy enters and leaves (P4 B0), by bar index; [] removes the marks. */
  setSignals(marks: readonly SignalMark[]): void {
    this.signalMarks = marks;
    this.setMarkers(this.indicatorMarkers);
  }

  /** Mark the unusual news bars with their headline counts (E9), by bar index; [] removes them. */
  setNews(marks: readonly NewsMark[]): void {
    this.newsMarks = marks;
    this.setMarkers(this.indicatorMarkers);
  }

  private renderMarkers(): void {
    if (this.markers === null) {
      if (this.markerData.length === 0) return;
      this.markers = createSeriesMarkers(this.main, this.markerData);
    } else {
      this.markers.setMarkers(this.markerData);
    }
  }

  /** Switch the main series' type, keeping data, markers and viewport. */
  setChartType(type: ChartType): void {
    if (type === this.chartType) return;
    this.chartType = type;
    this.recreateMain();
    this.renderCompare();
  }

  /** The bar field a Line or Area chart and the compared symbols draw. */
  setLineSource(source: LineSource): void {
    if (source === this.lineSource) return;
    this.lineSource = source;
    if (!drawsLine(this.chartType)) return;
    this.renderMain();
    this.renderCompare();
  }

  /** The field the main line and the compare lines draw: the close beside candles or bars. */
  private get field(): LineSource {
    return drawsLine(this.chartType) ? this.lineSource : 'close';
  }

  /** Repaint with another theme (light/dark), keeping data and viewport. */
  setTheme(theme: ChartTheme): void {
    this.baseTheme = theme;
    this.theme = {
      ...theme,
      up: this.display.upColor ?? theme.up,
      down: this.display.downColor ?? theme.down,
      candleUp: this.display.upColor ?? theme.candleUp,
      candleDown: this.display.downColor ?? theme.candleDown,
    };
    this.chart.applyOptions(themeOptions(this.theme));
    this.renderWatermark();
    this.recreateMain();
    this.renderCompare();
    this.renderVolume();
    this.renderSessions();
    // Level lines take their colour from the theme: redraw them (indicator data stays as is).
    for (const entry of this.lines.values()) {
      entry.levels = '';
      if (entry.plot !== 'histogram') {
        entry.series.applyOptions({ crosshairMarkerBorderColor: this.theme.background });
      }
    }
    this.setIndicatorLines(this.lastLines);
  }

  /** Settings › Dates & time changed (DEF2): the crosshair and the axis write their times again
   *  (new functions, so the chart sees a change and redraws). */
  refreshTimeLabels(): void {
    this.chart.applyOptions({
      localization: { locale: 'en-US', timeFormatter: (t: Time) => chartTimeLabel(t) },
      timeScale: { tickMarkFormatter: (t: Time, type: TickMarkType) => tickLabel(t, type) },
    });
  }

  /** The user's chart settings: candle colours, the last-price line, the volume. */
  setDisplay(display: ChartDisplay): void {
    const same = Object.entries(display).every(
      ([key, value]) => this.display[key as keyof ChartDisplay] === value,
    );
    if (same) return;
    // Only the watermark's text changed (another symbol or interval): no repaint of the series.
    const onlyWatermark = Object.entries(display).every(
      ([key, value]) =>
        key === 'watermark' ||
        key === 'synthetic' ||
        this.display[key as keyof ChartDisplay] === value,
    );
    this.display = display;
    if (onlyWatermark) {
      this.renderWatermark();
      return;
    }
    this.volume.applyOptions({ visible: this.hasVolume && display.volume });
    this.chart.applyOptions({
      layout: { fontSize: display.fontSize },
      grid: {
        vertLines: { visible: display.grid === 'both' || display.grid === 'vertical' },
        horzLines: { visible: display.grid === 'both' || display.grid === 'horizontal' },
      },
      crosshair: { mode: CROSSHAIR_MODES[display.crosshair] },
    });
    this.applyRightOffset();
    this.renderBreaks();
    this.renderCountdown();
    this.applyMargins();
    this.setTheme(this.baseTheme);
  }

  /**
   * Keep `height` CSS px free at the bottom of the price pane, under the volume, for the Ticker
   * background (ER1); 0 gives the band back. The bars and the volume move up by its share.
   */
  setTapeBand(height: number): void {
    if (this.disposed || height === this.tapeBand) return;
    this.tapeBand = height;
    this.applyMargins();
  }

  /** The Ticker's band in the chart's CSS px: the plot's width (the price scale is right of
   *  it), and its top and height; null with no band. */
  tapeArea(): { width: number; top: number; height: number } | null {
    if (this.disposed || this.tapeBand === 0) return null;
    const { width, height } = this.paneSize();
    const band = Math.min(this.tapeBand, height * MAX_TAPE_SHARE); // as applyMargins keeps it
    return { width, top: height - band, height: band };
  }

  /** The price and volume margins: quiet or not, and the Ticker's band at the bottom. */
  private applyMargins(): void {
    const quiet = this.display.quietVolume;
    const pane = this.chart.panes()[0]?.getHeight() ?? 0;
    const band = this.tapeBand > 0 && pane > 0 ? Math.min(this.tapeBand / pane, MAX_TAPE_SHARE) : 0;
    const key = `${String(quiet)}/${String(band)}`;
    if (key === this.margins) return;
    this.margins = key;
    const main = quiet ? QUIET_MAIN_MARGINS : MAIN_MARGINS;
    const volume = quiet ? QUIET_VOLUME_MARGINS : VOLUME_MARGINS;
    this.chart.applyOptions({
      rightPriceScale: { scaleMargins: { top: main.top, bottom: main.bottom + band } },
    });
    this.chart
      .priceScale(VOLUME_SCALE_ID)
      .applyOptions({ scaleMargins: { top: volume.top - band, bottom: band } });
  }

  /** Compare: draw these symbols' line source (the close beside candles
   *  or bars) as lines on the price scale (the % mode makes them
   *  start together), only at the chart's own bar times. */
  setCompare(compare: readonly CompareBars[]): void {
    this.compareBars = compare;
    this.renderCompare();
  }

  private renderCompare(): void {
    const wanted = new Set(this.compareBars.map((c) => c.symbol));
    for (const [symbol, series] of this.compareSeries) {
      if (wanted.has(symbol)) continue;
      this.chart.removeSeries(series);
      this.compareSeries.delete(symbol);
    }
    this.compareBars.forEach(({ symbol, bars }, i) => {
      const color = [this.theme.compare1, this.theme.compare2, this.theme.compare3][i % 3] ?? '';
      let series = this.compareSeries.get(symbol);
      if (series === undefined) {
        series = this.chart.addSeries(LineSeries, {
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          title: symbol,
          crosshairMarkerRadius: 3,
        });
        this.compareSeries.set(symbol, series);
      }
      series.applyOptions({ color, crosshairMarkerBorderColor: this.theme.background });
      series.setData(withTime(compareLine(this.times, bars, this.timeZone, this.field)));
    });
  }

  /** The symbol watermark on the price pane, in the theme's text colour (a library primitive). */
  private renderWatermark(): void {
    const { watermark: text, synthetic } = this.display;
    if (text === null && !synthetic) {
      this.watermark?.detach();
      this.watermark = null;
      return;
    }
    this.watermarkWidth = this.container.clientWidth;
    const room = this.watermarkWidth * WATERMARK_ROOM;
    const line = (value: string, alpha: number, size: number) => {
      // A line wider than the room shrinks to it (no width yet: as it is).
      let fontSize = size;
      if (room > 0) {
        this.measure ??= document.createElement('canvas').getContext('2d');
        if (this.measure !== null) {
          this.measure.font = `600 ${String(size)}px ${this.theme.fontFamily}`;
          const width = this.measure.measureText(value).width;
          if (width > room) fontSize = Math.floor((size * room) / width);
        }
      }
      return {
        text: value,
        color: withAlpha(this.theme.text, alpha),
        fontSize,
        fontStyle: '600',
        fontFamily: this.theme.fontFamily,
      };
    };
    const options = {
      horzAlign: 'center' as const,
      vertAlign: 'center' as const,
      lines: [
        ...(text === null ? [] : [line(text, WATERMARK_ALPHA, WATERMARK_SIZE)]),
        ...(synthetic ? [line('Synthetic', SYNTHETIC_ALPHA, SYNTHETIC_SIZE)] : []),
      ],
    };
    const pane = this.chart.panes()[0];
    if (this.watermark !== null) this.watermark.applyOptions(options);
    else if (pane !== undefined) this.watermark = createTextWatermark(pane, options);
  }

  /** Volume bars coloured by candle direction (the colours come from the theme). */
  private renderSessions(): void {
    const sessions = this.regularHours;
    this.sessionLayer.set(
      sessions === null ? [] : outsideRuns(this.barTimes, sessions, this.theme.textMuted),
    );
  }

  private renderVolume(): void {
    const alpha = this.display.quietVolume ? QUIET_VOLUME_ALPHA : VOLUME_ALPHA;
    const points = toVolume(
      this.bars,
      this.times,
      withAlpha(this.theme.candleUp, alpha),
      withAlpha(this.theme.candleDown, alpha),
    ).map((point, i) =>
      i < this.provisionalIndex
        ? point
        : { ...point, color: withAlpha(point.color, PROVISIONAL_ALPHA) },
    );
    this.volume.setData(this.hasVolume ? withTime(points) : []);
  }

  private recreateMain(): void {
    this.markers?.detach();
    this.markers = null;
    this.chart.removeSeries(this.main);
    this.main = this.createMainSeries(this.chartType);
    this.priceLineColor = '';
    this.main.attachPrimitive(this.sessionLayer);
    this.main.attachPrimitive(this.breakLayer);
    this.main.attachPrimitive(this.countdownLayer);
    this.main.attachPrimitive(this.backgroundLayer);
    this.main.attachPrimitive(this.foundLayer);
    this.main.attachPrimitive(this.gapLayer);
    this.main.attachPrimitive(this.profileLayer);
    this.main.attachPrimitive(this.tradeLayer);
    this.main.attachPrimitive(this.alertLines);
    this.main.attachPrimitive(this.drawingLayer);
    this.main.attachPrimitive(this.forecastLayer);
    this.main.attachPrimitive(this.equityLayer);
    this.main.attachPrimitive(this.replayLayer);
    this.attachPeriods();
    this.renderMain();
    this.renderMarkers();
    this.renderCostLines(); // the old series took its lines with it
  }

  /** Price-axis mode (normal, logarithmic, percent) and auto-fit. */
  setScale({ mode, autoScale }: ScaleOptions): void {
    this.chart.priceScale('right').applyOptions({ mode: SCALE_MODES[mode], autoScale });
    this.autoScale = this.chart.priceScale('right').options().autoScale;
  }

  /** Call `listener` when the user changes auto-fit on the price axis itself. */
  onAutoScaleChange(listener: (autoScale: boolean) => void): () => void {
    this.autoScaleListeners.add(listener);
    return () => {
      this.autoScaleListeners.delete(listener);
    };
  }

  /** The chart as an image (panes, axes, drawings; no crosshair, no alert lines) on the theme's
   *  background (the canvas is transparent), over `under` when given: the chart's background as an
   *  image (ER5; the backdrop is DOM beneath the canvas, so it is made outside the engine). */
  snapshot(under?: CanvasImageSource): HTMLCanvasElement {
    // The top layer holds the drawings; the editing marks on it (a selection, a hover, the drawing
    // being made, the replay pick) are left out. The library repaints before it copies.
    const { drawingView, replayPick } = this;
    this.drawingLayer.set({ ...drawingView, selectedId: null, hoverId: null, draft: null });
    this.replayLayer.set(null);
    this.alertLines.hide(true);
    let shot: HTMLCanvasElement;
    try {
      shot = this.chart.takeScreenshot(true);
    } finally {
      this.drawingLayer.set(drawingView);
      this.replayLayer.set(replayPick);
      this.alertLines.hide(false);
    }
    const out = document.createElement('canvas');
    out.width = shot.width;
    out.height = shot.height;
    const context = out.getContext('2d');
    if (context === null) return shot;
    context.fillStyle = this.theme.background;
    context.fillRect(0, 0, out.width, out.height);
    if (under !== undefined) context.drawImage(under, 0, 0, out.width, out.height);
    context.drawImage(shot, 0, 0);
    return out;
  }

  /** Back to the opening view: the latest bars and an auto-fitted price axis. */
  resetView(): void {
    if (this.bars.length > 0) {
      this.chart.timeScale().setVisibleLogicalRange(this.openingRange());
    }
    this.chart.priceScale('right').applyOptions({ autoScale: true });
    this.checkAutoScale();
  }

  /** Price at `y` px from the top of the chart, or null below the price pane. */
  priceAt(y: number): number | null {
    if (y < 0 || y > (this.chart.panes()[0]?.getHeight() ?? 0)) return null;
    return this.main.coordinateToPrice(y);
  }

  /** The height factor of each own-pane indicator's pane (by group), as the user sized them. */
  paneStretches(): Record<string, number> {
    const out: Record<string, number> = {};
    for (const entry of this.lines.values()) {
      // The lanes' pane sizes itself.
      if (entry.ownPane && entry.group !== LANES_GROUP) {
        out[entry.group] = entry.series.getPane().getStretchFactor();
      }
    }
    return out;
  }

  /** Size the panes of these indicators (now, and when their pane is created later); the
   *  heights already set for other panes stay (a template applied while a layout's view waits). */
  setPaneStretches(stretches: Readonly<Record<string, number>>): void {
    for (const [group, factor] of Object.entries(stretches)) this.stretches.set(group, factor);
    for (const entry of this.lines.values()) {
      const factor = this.stretches.get(entry.group);
      if (entry.ownPane && factor !== undefined) entry.series.getPane().setStretchFactor(factor);
    }
    this.lanesFit = '';
    this.fitLanes();
  }

  /** The bar under a pointer at `clientX` (page coordinates), clamped to the bars; null without. */
  barIndexAtClientX(clientX: number): number | null {
    return this.barAtX(clientX - this.container.getBoundingClientRect().left);
  }

  private barAtX(x: number): number | null {
    const logical = this.chart.timeScale().coordinateToLogical(x);
    return logical === null || this.bars.length === 0
      ? null
      : Math.min(Math.max(Math.round(logical), 0), this.bars.length - 1);
  }

  /** Replay start picking: mark this bar and shade the bars after it (null: none). */
  setReplayPick(index: number | null): void {
    this.replayPick = index;
    this.replayLayer.set(index);
  }

  /** The Equity compare panel's marks (bar indexes of the current bars; null: none). */
  setEquity(marks: EquityMarks | null): void {
    this.equityLayer.set(marks);
    this.equityPaneLayer.set(marks);
  }

  /** Show the forecast past its origin bar (null: none); the right margin makes room for it. */
  setForecast(view: ForecastView | null): void {
    this.forecastLayer.set(view);
    // Room for the bars drawn past the last one (a forecast made in the past needs none).
    const last = view?.bars.at(-1)?.index ?? 0;
    const ahead = Math.max(0, last - (this.bars.length - 1));
    this.forecastAhead = ahead;
    this.applyRightOffset();
  }

  /** Earlier periods over the chart (WV2), each in the chart's prices from bar `over` on: a line
   *  up to the last bar and dashes past it, with some room for them. */
  setPeriods(periods: readonly { values: readonly number[]; over: number }[]): void {
    const last = this.bars.length - 1;
    const colors = [this.theme.period1, this.theme.period2];
    this.periodLines.forEach(({ line, ahead }, i) => {
      const { values, over } = periods[i] ?? { values: [], over: 0 };
      const color = colors[i] ?? '';
      line.set(values.slice(0, last - over + 1), over, color, 2, undefined, true);
      ahead.set(values.slice(Math.max(0, last - over)), last, color, 2, 'dashed', true);
    });
    const past = periods.map(({ values, over }) => over + values.length - 1 - last);
    this.periodsAhead = Math.min(PERIOD_ROOM, Math.max(0, ...past));
    this.applyRightOffset();
  }

  /** The right margin: Settings' bars, or room for a forecast or an earlier period past the last
   *  bar. Only a change:
   *  applying the option scrolls to the latest bar, so a view scrolled back into the history, or
   *  pulled to more room than either margin gives, is put back afterwards (a restored view would be
   *  lost otherwise). */
  private applyRightOffset(): void {
    const margin = this.display.rightMargin;
    const past = Math.max(this.forecastAhead, this.periodsAhead);
    const offset = past > 0 ? Math.max(margin, past + 3) : margin;
    const ts = this.chart.timeScale();
    const was = ts.options().rightOffset;
    if (offset === was) return;
    const before = ts.getVisibleLogicalRange();
    ts.applyOptions({ rightOffset: offset });
    if (before === null) return;
    const room = before.to - (this.bars.length - 1);
    if (room < 0 || room > Math.max(was, offset) + 0.5) ts.setVisibleLogicalRange(before);
  }

  private openingRange(): LogicalRange {
    return initialRange(this.bars.length, this.display.barsAtOpen, this.display.rightMargin);
  }

  private renderBreaks(): void {
    const zone = this.display.sessionBreaks;
    this.breakLayer.set(zone === null ? [] : dayStarts(this.barTimes, zone));
  }

  /** The countdown's label now, or null (off, a closed market, the bar over, no bars). */
  private countdownLabel(): CountdownLabel | null {
    const { countdown, market, fontSize } = this.display;
    const last = this.bars.at(-1);
    const start = this.barTimes.at(-1);
    if (countdown === null || market === null || last === undefined || start === undefined) {
      return null;
    }
    const now = Date.now() / 1000;
    const end = barCloseAt(start, countdown, market, now);
    const y = this.priceToY(last.close);
    if (end === null || y === null) return null;
    return {
      y: y + Math.round(fontSize * COUNTDOWN_GAP),
      text: formatCountdown(end - now),
      color: last.close >= last.open ? this.theme.candleUp : this.theme.candleDown,
    };
  }

  /** Tick each second while a countdown is asked for. */
  private renderCountdown(): void {
    const on = this.display.countdown !== null && this.display.market !== null;
    if (on && this.countdownTimer === null) {
      this.countdownTimer = setInterval(() => {
        this.countdownLayer.update();
      }, 1000);
    } else if (!on && this.countdownTimer !== null) {
      clearInterval(this.countdownTimer);
      this.countdownTimer = null;
    }
    this.countdownLayer.update();
  }

  /** Draw a backtest's trades (bar indexes of the current bars, B2); [] removes them. */
  setTrades(boxes: readonly TradeBox[]): void {
    this.tradeBoxes = boxes;
    this.tradeLayer.set(boxes);
    this.setMarkers(this.indicatorMarkers);
  }

  /** Volume profiles (SA1): the visible range's, each session's and the drawings' spans. */
  setVolumeProfile(view: VolumeProfileView): void {
    this.profileLayer.set(view);
  }

  /** Show these gap zones (bar indexes of the current bars) under the bars. */
  setGaps(zones: readonly GapZone[]): void {
    this.gapLayer.set(zones);
  }

  /** Tint the bars Find found (WV1; indexes of the current bars), the one it is at strongly. */
  setFound(bars: readonly number[], at: number | undefined): void {
    const color = this.theme.warning;
    this.foundLayer.set(
      bars.map((i) => ({ start: i, end: i, color, alpha: i === at ? 0.5 : 0.2 })),
    );
  }

  /** The visible bar indexes (fractional), or null without bars. */
  visibleLogicalRange(): LogicalRange | null {
    return this.chart.timeScale().getVisibleLogicalRange();
  }

  /** Scroll so the bar at `index` is in the middle, keeping the zoom. */
  showBar(index: number): void {
    const range = this.chart.timeScale().getVisibleLogicalRange();
    const half = range === null ? 50 : (range.to - range.from) / 2;
    this.chart.timeScale().setVisibleLogicalRange({
      from: index - half,
      to: index + half,
    });
  }

  /** Show these drawings (plus the one being drawn) on the price pane. */
  setDrawings(view: DrawingView): void {
    this.drawingView = view;
    this.drawingLayer.set(view);
  }

  /** Pixel position (price pane, CSS px) of a drawing anchor; null without bars. */
  project(anchor: Anchor): Point | null {
    const logical = timeToLogical(this.barTimes, anchor.time);
    if (Number.isNaN(logical)) return null;
    const x = logicalToX(logical, (i) => this.chart.timeScale().logicalToCoordinate(i as Logical));
    const y = this.main.priceToCoordinate(anchor.price);
    return x === null || y === null ? null : { x, y };
  }

  /** The anchor under a pixel of the price pane, with its bar index; null without bars. */
  unproject(point: Point): { anchor: Anchor; logical: number } | null {
    const logical = this.chart.timeScale().coordinateToLogical(point.x);
    const price = this.main.coordinateToPrice(point.y);
    if (logical === null || price === null || this.barTimes.length === 0) return null;
    return { anchor: { time: logicalToTime(this.barTimes, logical), price }, logical };
  }

  /** The bar at a logical index (for the magnet), if loaded. */
  barAt(logical: number): Bar | undefined {
    return this.bars[Math.round(logical)];
  }

  /** Bars from anchor `a` to anchor `b`, and the volume of the bars they cover. */
  span(a: Anchor, b: Anchor): Span | null {
    const from = timeToLogical(this.barTimes, a.time);
    const to = timeToLogical(this.barTimes, b.time);
    if (Number.isNaN(from) || Number.isNaN(to)) return null;
    const volume = this.hasVolume ? (i: number) => this.bars[i]?.volume ?? 0 : null;
    return spanBetween(from, to, volume);
  }

  /** Pixel y of a price on the price pane. */
  priceToY(price: number): number | null {
    return this.main.priceToCoordinate(price);
  }

  /** Size of the price pane's plot area in CSS px. */
  paneSize(): { width: number; height: number } {
    return {
      width: this.chart.timeScale().width(),
      height: this.chart.panes()[0]?.getHeight() ?? 0,
    };
  }

  /** Let the chart pan and zoom with the mouse, or not (while a drawing is drawn or dragged). */
  setPanZoom(enabled: boolean): void {
    this.chart.applyOptions({ handleScroll: enabled, handleScale: enabled });
  }

  /** Fill the chart with the box between two points of the price pane: its bars and, on a
   *  normal axis, its prices (the axis leaves auto-fit; "auto" or a reset brings it back). */
  zoomTo(a: Point, b: Point): void {
    const ts = this.chart.timeScale();
    const [l1, l2] = [ts.coordinateToLogical(a.x), ts.coordinateToLogical(b.x)];
    const [p1, p2] = [this.main.coordinateToPrice(a.y), this.main.coordinateToPrice(b.y)];
    if (l1 === null || l2 === null || p1 === null || p2 === null) return;
    ts.setVisibleLogicalRange({ from: Math.min(l1, l2), to: Math.max(l1, l2) });
    const scale = this.chart.priceScale('right');
    // On a log or % axis the visible range is in the axis's own units, not prices: there the box
    // zooms the time only and the axis keeps fitting.
    if (scale.options().mode !== PriceScaleMode.Normal) return;
    scale.setAutoScale(false);
    scale.setVisibleRange({ from: Math.min(p1, p2), to: Math.max(p1, p2) });
    this.checkAutoScale();
  }

  /** The element the chart draws in (drawing interaction listens on it). */
  element(): HTMLElement {
    return this.container;
  }

  /**
   * Scroll to the latest bar, keeping the zoom. Not `animated` where the layout changes with it (a
   * replay's start and end): a chart resized during the slide stops half way.
   */
  scrollToLatest(animated = true): void {
    const ts = this.chart.timeScale();
    if (animated) ts.scrollToRealTime();
    else ts.scrollToPosition(ts.options().rightOffset, false);
  }

  /** Show the bars between two logical indices (fractions allowed). */
  setVisibleRange(range: LogicalRange): void {
    this.chart.timeScale().setVisibleLogicalRange(range);
  }

  /**
   * Mark bar `index` under another chart's crosshair (G9; null: none) with the vertical line
   * only: that chart's price means nothing here. Fires no crosshair event.
   */
  setSyncedCrosshair(index: number | null): void {
    const time = index === null ? undefined : this.times[index];
    const bar = index === null ? undefined : this.bars[index];
    const synced = time !== undefined && bar !== undefined;
    if (synced !== this.synced) {
      this.synced = synced;
      this.chart.applyOptions({
        crosshair: { horzLine: { visible: !synced, labelVisible: !synced } },
      });
    }
    if (synced) {
      this.chart.setCrosshairPosition(
        bar.close,
        typeof time === 'number' ? (time as UTCTimestamp) : time,
        this.main,
      );
    } else this.chart.clearCrosshairPosition();
  }

  /**
   * Call `listener` with the bar index under the crosshair (null when off the data), at most
   * once per animation frame. Returns an unsubscribe function.
   */
  onCrosshairMove(listener: CrosshairListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /** Call `listener` whenever the visible logical range changes (scroll, zoom, new data). */
  onVisibleRangeChange(listener: VisibleRangeListener): () => void {
    this.rangeListeners.add(listener);
    return () => {
      this.rangeListeners.delete(listener);
    };
  }

  dispose(): void {
    this.disposed = true;
    this.hover.cancel();
    if (this.countdownTimer !== null) clearInterval(this.countdownTimer);
    cancelAnimationFrame(this.layoutFrame);
    this.paneObserver?.disconnect();
    this.paneListeners.clear();
    this.listeners.clear();
    this.rangeListeners.clear();
    this.lines.clear();
    this.markers = null;
    this.autoScaleListeners.clear();
    window.removeEventListener('pointerup', this.checkAutoScale);
    this.container.removeEventListener('dblclick', this.checkAutoScale);
    this.chart.unsubscribeCrosshairMove(this.handleCrosshairMove);
    this.chart.unsubscribeClick(this.handleClick);
    this.pointerListeners.clear();
    this.clickListeners.clear();
    this.markerClickListeners.clear();
    this.chart.timeScale().unsubscribeVisibleLogicalRangeChange(this.handleRangeChange);
    this.chart.remove();
  }

  private createMainSeries(type: ChartType): ISeriesApi<SeriesType> {
    const { candleUp: up, candleDown: down, line } = this.theme;
    const options = {
      priceFormat: { type: 'price' as const, ...priceFormat(this.decimals) },
      priceLineVisible: this.display.lastPriceLine,
    };
    // The crosshair dot's ring: the library takes it from the (now transparent) chart background.
    const marker = { crosshairMarkerBorderColor: this.theme.background };
    switch (type) {
      case 'bars':
        return this.chart.addSeries(BarSeries, { ...options, upColor: up, downColor: down });
      case 'line':
        return this.chart.addSeries(LineSeries, {
          ...options,
          ...marker,
          color: line,
          lineWidth: 2,
        });
      case 'baseline':
        // Above or below the first visible bar's value (`renderBaseline` moves the level).
        return this.chart.addSeries(BaselineSeries, {
          ...options,
          ...marker,
          lineWidth: 2,
          topLineColor: up,
          topFillColor1: withAlpha(up, AREA_TOP_ALPHA),
          topFillColor2: withAlpha(up, AREA_BOTTOM_ALPHA),
          bottomLineColor: down,
          bottomFillColor1: withAlpha(down, AREA_BOTTOM_ALPHA),
          bottomFillColor2: withAlpha(down, AREA_TOP_ALPHA),
        });
      case 'area':
        return this.chart.addSeries(AreaSeries, {
          ...options,
          ...marker,
          lineColor: line,
          lineWidth: 2,
          topColor: withAlpha(line, AREA_TOP_ALPHA),
          bottomColor: withAlpha(line, AREA_BOTTOM_ALPHA),
        });
      case 'candles':
      case 'hollow':
      case 'heikin_ashi':
        return this.chart.addSeries(CandlestickSeries, {
          ...options,
          upColor: this.upBody,
          downColor: down,
          borderUpColor: up,
          borderDownColor: down,
          wickUpColor: up,
          wickDownColor: down,
        });
    }
  }

  private renderMain(): void {
    this.main.applyOptions({ priceFormat: { type: 'price', ...priceFormat(this.decimals) } });
    this.main.setData(this.mainPoints(0));
    this.paintPriceLine();
    this.baseValue = null;
    this.renderBaseline();
  }

  /** Baseline's level: the line's value at the first visible bar (set only when it changes). */
  private renderBaseline(): void {
    if (this.chartType !== 'baseline' || this.bars.length === 0) return;
    const range = this.chart.timeScale().getVisibleLogicalRange();
    const first = range === null ? 0 : Math.ceil(range.from);
    const bar = this.bars[Math.min(Math.max(first, 0), this.bars.length - 1)];
    const price = bar?.[this.field];
    if (price === undefined || price === this.baseValue) return;
    this.baseValue = price;
    this.main.applyOptions({ baseValue: { type: 'price', price } });
  }

  /** The main series' points of the bars from index `from` on. */
  private mainPoints(from: number) {
    const bars = this.bars.slice(from);
    const times = this.times.slice(from);
    const { candleUp: up, candleDown: down } = this.theme;
    switch (this.chartType) {
      case 'line':
      case 'area':
      case 'baseline':
        return withTime(toLine(bars, times, this.field));
      case 'hollow':
        return withTime(this.faded(toHollowCandles(bars, times, up, down), from));
      case 'candles':
      case 'bars':
      case 'heikin_ashi':
        return withTime(this.faded(toCandles(bars, times), from));
    }
  }

  /** `points` of the bars from index `from` on, the provisional ones faded. */
  private faded<T extends CandlePoint>(points: T[], from: number): (T | ColoredCandlePoint)[] {
    const fade = (color: string): string => withAlpha(color, PROVISIONAL_ALPHA);
    const first = Math.max(0, this.provisionalIndex - from);
    const { candleUp, candleDown } = this.theme;
    return fadeFrom(points, first, candleUp, candleDown, fade, this.upBody);
  }

  /** A rising candle's body: empty in Terminal mode's Candles (ER6), else the up colour. */
  private get upBody(): string {
    return this.display.hollowUp && this.chartType === 'candles' ? HOLLOW : this.theme.candleUp;
  }

  /**
   * The last price's axis label (and line) take the body of the last bar in view (the library's
   * way), so an empty body would hide them: a hollow candle, Terminal mode's rising one (ER6). They
   * take its outline then. Scrolled back, the line at the newest price shares the label's colour.
   */
  private paintPriceLine(): void {
    const last = this.bars.length - 1;
    const range = this.chart.timeScale().getVisibleLogicalRange();
    const i = range === null ? last : Math.min(last, Math.floor(range.to));
    const bar = this.bars[i];
    const reference = (this.bars[i - 1] ?? bar)?.close ?? 0;
    const { candleUp, candleDown } = this.theme;
    let color = '';
    if (bar !== undefined && this.chartType === 'hollow' && bar.close > bar.open) {
      color = bar.close >= reference ? candleUp : candleDown; // toHollowCandles' outline
    } else if (bar !== undefined && this.upBody === HOLLOW && bar.close >= bar.open) {
      color = candleUp;
    }
    if (color === this.priceLineColor) return;
    this.priceLineColor = color;
    this.main.applyOptions({ priceLineColor: color });
  }

  /**
   * A live price (A3): the last bar closes at it and its high and low stretch to hold it. Only
   * that bar is redrawn; the next `setBars` replaces it. Returns the bar as drawn (null: no bars).
   */
  setLastPrice(price: number): Bar | null {
    const index = this.bars.length - 1;
    const last = this.bars[index];
    if (last === undefined) return null;
    const bar = {
      ...last,
      close: price,
      high: Math.max(last.high, price),
      low: Math.min(last.low, price),
    };
    this.bars = [...this.bars.slice(0, index), bar];
    // From the bar before: a hollow candle takes its colour from the previous close.
    const point = this.mainPoints(Math.max(0, index - 1)).at(-1);
    if (point !== undefined) this.main.update(point);
    this.paintPriceLine();
    return bar;
  }

  private readonly handleCrosshairMove = (param: MouseEventParams): void => {
    this.hover.push(crosshairIndex(param.logical, param.time !== undefined, this.bars.length));
    const at = this.pointerAt(param);
    for (const listener of this.pointerListeners) listener(at);
  };

  private readonly handleClick = (param: MouseEventParams): void => {
    const id = param.hoveredInfo?.objectId;
    if (typeof id === 'string' && this.eventMarks.some((m) => m.id === id)) {
      for (const listener of this.markerClickListeners) listener(id);
      return;
    }
    const at = this.pointerAt(param);
    if (at !== null) for (const listener of this.clickListeners) listener(at);
  };

  private pointerAt(param: MouseEventParams): ChartPointer | null {
    const { point, logical } = param;
    if (point === undefined || logical === undefined || (param.paneIndex ?? 0) !== 0) return null;
    const price = this.main.coordinateToPrice(point.y);
    return price === null ? null : { logical, price, x: point.x, y: point.y };
  }

  /** The pointer over the chart (also past the last bar, where the forecast is), or null. */
  onPointer(listener: PointerListener): () => void {
    this.pointerListeners.add(listener);
    return () => {
      this.pointerListeners.delete(listener);
    };
  }

  /** A click on the chart, with its logical index and price. */
  onClick(listener: (at: ChartPointer) => void): () => void {
    this.clickListeners.add(listener);
    return () => {
      this.clickListeners.delete(listener);
    };
  }

  private readonly handleRangeChange = (range: LwcLogicalRange | null): void => {
    this.renderBaseline();
    this.paintPriceLine();
    const value = range === null ? null : { from: range.from, to: range.to };
    for (const listener of this.rangeListeners) listener(value);
  };
}

/** A marker output's fixed position from its style, if it has one. */
function markerPosition(position: string | undefined): 'aboveBar' | 'belowBar' | undefined {
  if (position === 'above') return 'aboveBar';
  if (position === 'below') return 'belowBar';
  return undefined;
}
