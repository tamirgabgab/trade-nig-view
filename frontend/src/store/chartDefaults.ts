import { isRecord } from '../api/client.ts';
import { isInterval, type Interval } from '../api/bars.ts';
import type { IndicatorInfo, ParamInfo, ParamValue, Params } from '../api/indicators.ts';
import type { AppSettings } from '../api/settings.ts';
import {
  DEFAULT_CHART_TYPE,
  isChartType,
  isLineSource,
  isScaleMode,
  type ChartType,
  type LineSource,
  type ScaleMode,
} from '../chart/chartTypes.ts';
import { oneOf } from '../components/formatNumber.ts';
import { sanitizePersisted as sanitizeChart, type ChartSettings } from './chartStore.ts';
import {
  sanitizePersisted as sanitizeIndicators,
  withInterval,
  stylesDoc,
  stylesOf,
  uidSeq,
  type IndicatorInstance,
} from './indicatorStore.ts';

/**
 * Settings › Chart (DEF4, ADR 0125): how every chart looks (at once on every chart, as the
 * candle colours) and what a new chart opens with (ETH, ADJ and the default chart). Every
 * default is today's look.
 */

export const GRID_LINES = ['both', 'horizontal', 'vertical', 'off'] as const;
export const CROSSHAIRS = ['free', 'close', 'ohlc'] as const;
export const LEGEND_VALUES = ['both', 'ohlc', 'change'] as const;
export const LANE_STYLES = ['wave', 'filled'] as const;
export const BARS_AT_OPEN = [50, 1000] as const;
export const RIGHT_MARGIN = [0, 50] as const;
/** The grid's split, ‰ of the grid (as `panelWidthStore`'s columns and rows). */
export const SPLIT = [250, 750] as const;
export const SMALL_WIDTH = [400, 1000] as const;
export const SMALL_HEIGHT = [300, 800] as const;
/** The volume profile's ranges (DEF12): rows, value area % and the visible one's width %. */
export const PROFILE_ROWS_RANGE = [8, 100] as const;
export const VALUE_AREA_RANGE = [50, 95] as const;
export const PROFILE_WIDTH_RANGE = [10, 50] as const;

/** "Save as default chart": what a new chart opens with (the symbol is the active chart's). */
export interface DefaultChart {
  interval: Interval;
  chartType: ChartType;
  lineSource: LineSource;
  scaleMode: ScaleMode;
  /** Their full params and styles, as a saved layout keeps them. */
  indicators: IndicatorInstance[];
}

export interface ChartDefaults {
  grid: (typeof GRID_LINES)[number];
  crosshair: (typeof CROSSHAIRS)[number];
  legend: (typeof LEGEND_VALUES)[number];
  barsAtOpen: number;
  rightMargin: number;
  sessionBreaks: boolean;
  countdown: boolean;
  /** The strip under the main chart with the loaded history and the visible window (UT8). */
  navigator: boolean;
  /** The Logic analyzer's lanes (LK9b): a line between 0 and 1, or filled blocks. */
  laneStyle: (typeof LANE_STYLES)[number];
  /** A new chart's ETH and ADJ. */
  extended: boolean;
  adjusted: boolean;
  split: { columns: number; rows: number };
  /** Under either size a chart of a grid is small; null: never. */
  smallChart: { width: number; height: number } | null;
  defaultChart: DefaultChart | null;
  /** What the chart marks on its bars (LP2): the calendar's events and your trades. */
  marks: ChartMarks;
  /** The volume profile's (DEF12): the visible range's, the sessions' and a new drawing's. */
  profile: ProfileDefaults;
}

export interface ProfileDefaults {
  rows: number;
  valueAreaPct: number;
  widthPct: number;
}

export const PROFILE_DEFAULTS: ProfileDefaults = { rows: 24, valueAreaPct: 70, widthPct: 25 };

export interface ChartMarks {
  earnings: boolean;
  dividends: boolean;
  splits: boolean;
  halfDays: boolean;
  journal: boolean;
  paper: boolean;
  /** The real portfolio's trades and each account's average cost (XY16). */
  ledger: boolean;
  /** The real accounts hidden from the chart (a new account shows). */
  ledgerOff: number[];
  /** A line at each active price alert's level (QW3). */
  alerts: boolean;
}

/** The marks that are a switch each. */
export type MarkSwitch = Exclude<keyof ChartMarks, 'ledgerOff'>;

export const CHART_MARKS: ChartMarks = {
  earnings: true,
  dividends: true,
  splits: true,
  halfDays: true,
  journal: true,
  paper: false,
  ledger: true,
  ledgerOff: [],
  alerts: true,
};

/** Under either size a chart of a grid is small (UX11). */
export const SMALL_CHART = { width: 600, height: 420 };

export const CHART_DEFAULTS: ChartDefaults = {
  grid: 'both',
  crosshair: 'free',
  legend: 'both',
  barsAtOpen: 150,
  rightMargin: 5,
  sessionBreaks: false,
  countdown: false,
  navigator: true,
  laneStyle: 'wave',
  extended: false,
  adjusted: true,
  split: { columns: 500, rows: 500 },
  smallChart: SMALL_CHART,
  defaultChart: null,
  marks: CHART_MARKS,
  profile: PROFILE_DEFAULTS,
};

const whole = (v: unknown, [lo, hi]: readonly [number, number], fallback: number): number =>
  typeof v === 'number' && Number.isInteger(v) && v >= lo && v <= hi ? v : fallback;

function sanitizeDefaultChart(value: unknown): DefaultChart | null {
  if (!isRecord(value) || !isInterval(value['interval'])) return null;
  return {
    interval: value['interval'],
    chartType: isChartType(value['chartType']) ? value['chartType'] : DEFAULT_CHART_TYPE,
    lineSource: isLineSource(value['lineSource']) ? value['lineSource'] : 'close',
    scaleMode: isScaleMode(value['scaleMode']) ? value['scaleMode'] : 'normal',
    indicators: sanitizeIndicators({ instances: value['indicators'] }).instances,
  };
}

/** Only well-formed values survive; anything else is today's. */
export function sanitizeChartDefaults(value: unknown): ChartDefaults {
  const r = isRecord(value) ? value : {};
  const d = CHART_DEFAULTS;
  const split = isRecord(r['split']) ? r['split'] : {};
  const small = r['smallChart'];
  return {
    grid: oneOf(GRID_LINES, r['grid'], d.grid),
    crosshair: oneOf(CROSSHAIRS, r['crosshair'], d.crosshair),
    legend: oneOf(LEGEND_VALUES, r['legend'], d.legend),
    barsAtOpen: whole(r['barsAtOpen'], BARS_AT_OPEN, d.barsAtOpen),
    rightMargin: whole(r['rightMargin'], RIGHT_MARGIN, d.rightMargin),
    sessionBreaks: r['sessionBreaks'] === true,
    countdown: r['countdown'] === true,
    navigator: r['navigator'] !== false,
    laneStyle: oneOf(LANE_STYLES, r['laneStyle'], 'wave'),
    extended: r['extended'] === true,
    adjusted: r['adjusted'] !== false,
    split: {
      columns: whole(split['columns'], SPLIT, d.split.columns),
      rows: whole(split['rows'], SPLIT, d.split.rows),
    },
    smallChart:
      small === null
        ? null
        : isRecord(small)
          ? {
              width: whole(small['width'], SMALL_WIDTH, SMALL_CHART.width),
              height: whole(small['height'], SMALL_HEIGHT, SMALL_CHART.height),
            }
          : d.smallChart,
    defaultChart: sanitizeDefaultChart(r['defaultChart']),
    marks: sanitizeMarks(r['marks']),
    profile: sanitizeProfile(r['profile']),
  };
}

function sanitizeProfile(value: unknown): ProfileDefaults {
  const r = isRecord(value) ? value : {};
  const d = PROFILE_DEFAULTS;
  return {
    rows: whole(r['rows'], PROFILE_ROWS_RANGE, d.rows),
    valueAreaPct: whole(r['valueAreaPct'], VALUE_AREA_RANGE, d.valueAreaPct),
    widthPct: whole(r['widthPct'], PROFILE_WIDTH_RANGE, d.widthPct),
  };
}

function sanitizeMarks(value: unknown): ChartMarks {
  const r = isRecord(value) ? value : {};
  const flag = (key: MarkSwitch) => (typeof r[key] === 'boolean' ? r[key] : CHART_MARKS[key]);
  const off = Array.isArray(r['ledgerOff']) ? (r['ledgerOff'] as unknown[]) : [];
  return {
    earnings: flag('earnings'),
    dividends: flag('dividends'),
    splits: flag('splits'),
    halfDays: flag('halfDays'),
    journal: flag('journal'),
    paper: flag('paper'),
    ledger: flag('ledger'),
    ledgerOff: off.filter((id): id is number => Number.isInteger(id) && (id as number) > 0),
    alerts: flag('alerts'),
  };
}

type ChartDoc = AppSettings['chart'];

/** The document's fields of these defaults. */
export function chartDefaultsDoc(c: ChartDefaults): Omit<ChartDoc, keyof LookDoc> {
  const dc = c.defaultChart;
  return {
    grid: c.grid,
    crosshair: c.crosshair,
    legend: c.legend,
    bars_at_open: c.barsAtOpen,
    right_margin: c.rightMargin,
    session_breaks: c.sessionBreaks,
    countdown: c.countdown,
    navigator: c.navigator,
    lane_style: c.laneStyle,
    extended: c.extended,
    adjusted: c.adjusted,
    split: c.split,
    small_chart: c.smallChart,
    marks: {
      earnings: c.marks.earnings,
      dividends: c.marks.dividends,
      splits: c.marks.splits,
      half_days: c.marks.halfDays,
      journal: c.marks.journal,
      paper: c.marks.paper,
      ledger: c.marks.ledger,
      ledger_off: c.marks.ledgerOff,
      alerts: c.marks.alerts,
    },
    profile: {
      rows: c.profile.rows,
      value_area_pct: c.profile.valueAreaPct,
      width_pct: c.profile.widthPct,
    },
    default_chart:
      dc === null
        ? null
        : {
            interval: dc.interval,
            chart_type: dc.chartType,
            line_source: dc.lineSource,
            scale_mode: dc.scaleMode,
            indicators: dc.indicators.map((i) => ({
              uid: i.uid,
              id: i.id,
              params: i.params,
              styles: stylesDoc(i.styles),
              visible: i.visible,
              ...withInterval(i.interval),
            })),
          },
  };
}

type LookDoc = Pick<
  ChartDoc,
  'up_color' | 'down_color' | 'last_price_line' | 'volume' | 'quiet_volume'
>;

/** These defaults from the document's chart section. */
export function chartDefaultsOf(doc: ChartDoc): ChartDefaults {
  const dc = doc.default_chart;
  return sanitizeChartDefaults({
    grid: doc.grid,
    crosshair: doc.crosshair,
    legend: doc.legend,
    barsAtOpen: doc.bars_at_open,
    rightMargin: doc.right_margin,
    sessionBreaks: doc.session_breaks,
    countdown: doc.countdown,
    navigator: doc.navigator,
    laneStyle: doc.lane_style,
    extended: doc.extended,
    adjusted: doc.adjusted,
    split: doc.split,
    smallChart: doc.small_chart,
    marks:
      doc.marks === undefined
        ? undefined
        : { ...doc.marks, halfDays: doc.marks.half_days, ledgerOff: doc.marks.ledger_off },
    profile:
      doc.profile === undefined
        ? undefined
        : {
            rows: doc.profile.rows,
            valueAreaPct: doc.profile.value_area_pct,
            widthPct: doc.profile.width_pct,
          },
    defaultChart:
      dc === null || dc === undefined
        ? null
        : {
            interval: dc.interval,
            chartType: dc.chart_type,
            lineSource: dc.line_source,
            scaleMode: dc.scale_mode,
            indicators: (dc.indicators ?? []).map((i) => ({
              ...i,
              styles: stylesOf(i.styles),
            })),
          },
  });
}

/** The default chart of a chart as it is now (its uids kept; a new chart gets its own). */
export function defaultChartOf(chart: ChartSettings, instances: IndicatorInstance[]): DefaultChart {
  return {
    interval: chart.interval,
    chartType: chart.chartType,
    lineSource: chart.lineSource,
    scaleMode: chart.scaleMode,
    indicators: instances,
  };
}

/** A value the param takes: its type, within its limits, one of its options. */
export function validParam(spec: ParamInfo, value: ParamValue): boolean {
  if (typeof value !== typeof spec.default) return false;
  if (typeof value === 'number') {
    if (spec.type !== 'float' && !Number.isInteger(value)) return false;
    return (spec.min === null || value >= spec.min) && (spec.max === null || value <= spec.max);
  }
  return typeof value !== 'string' || spec.options.length === 0 || spec.options.includes(value);
}

/**
 * The default chart against the registry (the user's answer: quietly): an indicator it no longer
 * has is dropped, and so is a param it no longer has or out of its limits (the registry's default
 * then applies) and a style of an output it no longer draws. The same object when nothing changed.
 */
export function checkedAgainst(dc: DefaultChart, registry: readonly IndicatorInfo[]): DefaultChart {
  const specs = new Map(registry.map((s) => [s.id, s]));
  const indicators = dc.indicators.flatMap((i) => {
    const spec = specs.get(i.id);
    if (spec === undefined) return [];
    const params: Params = {};
    for (const [name, value] of Object.entries(i.params)) {
      const p = spec.params.find((q) => q.name === name);
      if (p !== undefined && validParam(p, value)) params[name] = value;
    }
    const outputs = new Set(spec.outputs.map((o) => o.name));
    const styles = Object.fromEntries(Object.entries(i.styles).filter(([n]) => outputs.has(n)));
    const same =
      Object.keys(params).length === Object.keys(i.params).length &&
      Object.keys(styles).length === Object.keys(i.styles).length;
    return [same ? i : { ...i, params, styles }];
  });
  const changed =
    indicators.length !== dc.indicators.length || indicators.some((i, k) => i !== dc.indicators[k]);
  return changed ? { ...dc, indicators } : dc;
}

/** The default chart's indicators with new uids after `taken` (unique across the charts). */
function freshInstances(
  dc: DefaultChart,
  taken: readonly IndicatorInstance[],
): IndicatorInstance[] {
  let seq = Math.max(0, ...taken.map((i) => uidSeq(i.uid)));
  return dc.indicators.map((i) => ({ ...i, uid: `${i.id}-${String(++seq)}` }));
}

/**
 * A chart opened for the first time: on `symbol`, the rest from the default chart (the interval
 * the active chart's while Sync interval is on); without one, today's: the active chart's
 * interval, type and source, no indicators. ETH and ADJ from these defaults.
 */
export function newChart(
  defaults: ChartDefaults,
  active: Pick<ChartSettings, 'symbol' | 'interval' | 'chartType' | 'lineSource'>,
  syncInterval: boolean,
  taken: readonly IndicatorInstance[],
): { chart: ChartSettings; instances: IndicatorInstance[] } {
  const dc = defaults.defaultChart;
  const base = { extended: defaults.extended, adjusted: defaults.adjusted };
  if (dc === null) {
    const { symbol, interval, chartType, lineSource } = active;
    return {
      chart: sanitizeChart({ symbol, interval, chartType, lineSource, ...base }),
      instances: [],
    };
  }
  return {
    chart: sanitizeChart({
      ...base,
      symbol: active.symbol,
      interval: syncInterval ? active.interval : dc.interval,
      chartType: dc.chartType,
      lineSource: dc.lineSource,
      scaleMode: dc.scaleMode,
    }),
    instances: freshInstances(dc, taken),
  };
}
