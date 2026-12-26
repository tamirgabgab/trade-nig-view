/**
 * Indicator registry (GET /api/indicators) and values (POST /api/indicators/compute).
 * The whole indicator UI is generated from the registry, so adding an indicator needs no change here.
 */
import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query';

import type { Bar, Interval } from './bars.ts';
import type { BarTransform } from '../chart/chartTypes.ts';
import { intervalSeconds } from '../chart/syncTime.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { formatDay } from '../components/calendar.ts';
import { timeToDay } from '../components/timeParam.ts';
import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { newestData } from './newestData.ts';

export type ParamValue = boolean | number | string;
export type Params = Record<string, ParamValue>;
export type ParamType = Schemas['ParamInfo']['type'];
export type IndicatorCategory = Schemas['IndicatorInfo']['category'];

export interface ParamInfo {
  name: string;
  type: ParamType;
  default: ParamValue;
  label: string;
  min: number | null;
  max: number | null;
  step: number | null;
  options: string[];
  /** Display names of `options` (same order and length). */
  optionLabels: string[];
  /** The bool / enum param that switches this one on (true, or not "none"); null = always on. */
  requires: string | null;
}

export interface OutputInfo {
  name: string;
  label: string;
  plot: Schemas['OutputInfo']['plot'];
  color: string;
  lineWidth: number;
  /** Extra colours by role, e.g. markers' `up` / `down`. */
  style: Record<string, string>;
  /** As `ParamInfo.requires`: the line exists only while that param switches it on. */
  requires: string | null;
  /** Rules may read it (false: drawn left of its bar, Ichimoku's lagging span; ADR 0177). */
  readable: boolean;
}

export interface IndicatorInfo {
  id: string;
  version: number;
  name: string;
  shortName: string;
  category: IndicatorCategory;
  /** The category's name in the UI, from the registry (ADR 0076). */
  categoryLabel: string;
  overlay: boolean;
  params: ParamInfo[];
  outputs: OutputInfo[];
  levels: number[];
  /** Shade the band between these two levels in the indicator's pane (RSI 30–70), or null. */
  levelFill: readonly [number, number] | null;
  learnSlug: string;
  description: string;
  /** Values only on intraday bars (VWAP): empty on daily and longer. */
  intradayOnly: boolean;
  /** Can be computed on a longer interval and shown on the chart's bars (LP8). */
  higherInterval: boolean;
}

const PARAM_TYPES: readonly ParamType[] = [
  'int',
  'float',
  'bool',
  'enum',
  'source',
  'time',
  'text',
];
/** A text param (an expression, NT3) in the legend: its first characters. */
const LEGEND_TEXT = 24;
const PLOTS: readonly OutputInfo['plot'][] = ['line', 'histogram', 'area', 'markers', 'background'];

function str(value: unknown, field: string): string {
  if (typeof value !== 'string') throw new Error(`Expected string for ${field}`);
  return value;
}

function numOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function isParamValue(value: unknown): value is ParamValue {
  return typeof value === 'boolean' || typeof value === 'string' || typeof value === 'number';
}

function strings(value: unknown): string[] {
  return Array.isArray(value)
    ? (value as unknown[]).filter((v): v is string => typeof v === 'string')
    : [];
}

function stringRecord(value: unknown): Record<string, string> {
  if (!isRecord(value)) return {};
  return Object.fromEntries(
    Object.entries(value).filter(
      (entry): entry is [string, string] => typeof entry[1] === 'string',
    ),
  );
}

function numberRecord(value: unknown): Record<string, number> {
  if (!isRecord(value)) return {};
  return Object.fromEntries(
    Object.entries(value).filter(
      (entry): entry is [string, number] => typeof entry[1] === 'number',
    ),
  );
}

function parseParam(item: unknown): ParamInfo {
  if (!isRecord(item)) throw new Error('Unexpected indicator param');
  const field = fieldsOf<Schemas['ParamInfo']>(item);
  const type = field('type');
  const value = field('default');
  if (!PARAM_TYPES.includes(type as ParamType)) throw new Error('Unexpected param type');
  if (!isParamValue(value)) throw new Error('Unexpected param default');
  const options = strings(field('options'));
  const labels = strings(field('option_labels'));
  const requires = field('requires');
  return {
    name: str(field('name'), 'param name'),
    type: type as ParamType,
    default: value,
    label: str(field('label'), 'param label'),
    min: numOrNull(field('min')),
    max: numOrNull(field('max')),
    step: numOrNull(field('step')),
    options,
    optionLabels: labels.length === options.length ? labels : options,
    requires: typeof requires === 'string' ? requires : null,
  };
}

function parseOutput(item: unknown): OutputInfo {
  if (!isRecord(item)) throw new Error('Unexpected indicator output');
  const field = fieldsOf<Schemas['OutputInfo']>(item);
  const plot = field('plot');
  if (!PLOTS.includes(plot as OutputInfo['plot'])) throw new Error('Unexpected plot style');
  const width = field('line_width');
  const requires = field('requires');
  return {
    name: str(field('name'), 'output name'),
    label: str(field('label'), 'output label'),
    plot: plot as OutputInfo['plot'],
    color: str(field('color'), 'output color'),
    lineWidth: typeof width === 'number' ? width : 2,
    style: stringRecord(field('style')),
    requires: typeof requires === 'string' ? requires : null,
    readable: field('readable') !== false,
  };
}

function parseIndicator(item: unknown): IndicatorInfo {
  if (!isRecord(item)) throw new Error('Unexpected indicator entry');
  const field = fieldsOf<Schemas['IndicatorInfo']>(item);
  const params = field('params');
  const outputs = field('outputs');
  const levels = field('levels');
  const fill = field('level_fill');
  if (!Array.isArray(params) || !Array.isArray(outputs)) throw new Error('Unexpected indicator');
  const category = str(field('category'), 'category');
  return {
    id: str(field('id'), 'id'),
    version: Number(field('version')),
    name: str(field('name'), 'name'),
    shortName: str(field('short_name'), 'short_name'),
    category: category as IndicatorCategory,
    categoryLabel: str(field('category_label'), 'category_label'),
    overlay: field('overlay') === true,
    params: (params as unknown[]).map(parseParam),
    outputs: (outputs as unknown[]).map(parseOutput),
    levels: Array.isArray(levels)
      ? (levels as unknown[]).filter((v): v is number => typeof v === 'number')
      : [],
    levelFill:
      Array.isArray(fill) && typeof fill[0] === 'number' && typeof fill[1] === 'number'
        ? [fill[0], fill[1]]
        : null,
    learnSlug: str(field('learn_slug'), 'learn_slug'),
    description: typeof field('description') === 'string' ? (field('description') as string) : '',
    intradayOnly: field('intraday_only') === true,
    higherInterval: field('higher_interval') !== false,
  };
}

export function parseIndicatorList(body: unknown): IndicatorInfo[] {
  if (!Array.isArray(body)) throw new Error('Unexpected /api/indicators response');
  return (body as unknown[]).map(parseIndicator);
}

/** The registry's query; it only changes when the backend is updated. */
export const INDICATOR_LIST = {
  queryKey: ['indicators'],
  queryFn: ({ signal }: { signal: AbortSignal }) =>
    apiGet('/indicators', parseIndicatorList, { signal }),
  staleTime: Infinity,
};

export function useIndicatorList() {
  return useQuery(INDICATOR_LIST);
}

/** `params` limited to the spec's parameters, defaults filling the gaps (old saved instances). */
export function effectiveParams(spec: IndicatorInfo, params: Params): Params {
  const out: Params = {};
  for (const p of spec.params) {
    const value = params[p.name];
    out[p.name] = value !== undefined && typeof value === typeof p.default ? value : p.default;
  }
  return out;
}

export function defaultParams(spec: IndicatorInfo): Params {
  return effectiveParams(spec, {});
}

/** Display name of an enum value ("SMMA (RMA)" for "smma"); the value itself if unknown. */
export function optionLabel(param: ParamInfo, value: string): string {
  return param.optionLabels[param.options.indexOf(value)] ?? value;
}

/** False while the param that switches `item` (a param or an output) on is off (false or "none"). */
export function isActive(
  spec: IndicatorInfo,
  item: { requires: string | null },
  params: Params,
): boolean {
  const switchParam = spec.params.find((p) => p.name === item.requires);
  if (switchParam === undefined) return true;
  const value = params[switchParam.name] ?? switchParam.default;
  return value !== false && value !== 'none' && isActive(spec, switchParam, params);
}

/** A time param (UTC seconds) as its day, `formatDay`'s way; null while unset (0). */
function anchorDay(seconds: number): string | null {
  return seconds > 0 ? formatDay(timeToDay(seconds)) : null;
}

/** One input as the legend shows it, or null to leave it out. */
function shownValue(param: ParamInfo, value: ParamValue): string | null {
  const numeric = param.type === 'int' || param.type === 'float';
  // Numbers always show (except a zero offset); a source, type or switch only when changed.
  if (value === param.default && (!numeric || param.name === 'offset')) return null;
  if (value === 'none') return null;
  if (param.type === 'bool') return value === true ? param.label : null;
  if (param.type === 'time') return typeof value === 'number' ? anchorDay(value) : null;
  if (param.type === 'text' && typeof value === 'string')
    return value.length > LEGEND_TEXT ? `${value.slice(0, LEGEND_TEXT - 1)}…` : value;
  if (param.type === 'enum' && typeof value === 'string') {
    // The short form: "HMA (Hull)" -> "HMA".
    return optionLabel(param, value).split(' ')[0] ?? value;
  }
  return String(value);
}

/**
 * Short legend label: "EMA 20", "EMA 20 hl2", "MACD 12 26 9", "MA Cross HMA 9 21": every number
 * (a non-zero offset too), and other inputs only when they differ from the default.
 */
export function instanceLabel(spec: IndicatorInfo, params: Params): string {
  const shown = spec.params
    .filter((p) => isActive(spec, p, params))
    .map((p) => shownValue(p, params[p.name] ?? p.default))
    .filter((text): text is string => text !== null);
  return [spec.shortName, ...shown].join(' ');
}

export interface ComputeData {
  id: string;
  params: Params;
  time: (string | number)[];
  outputs: Record<string, (number | null)[]>;
  warmup: number;
  /** Bars the chart draws the outputs to the left of their bar (pivots: the right bars). */
  displayShift: number;
  /** Bars a named output is drawn from its bar: right (> 0, past the last bar too) or left. */
  offsets: Record<string, number>;
  /** Why the values are empty although nothing failed (a symbol without volume). */
  note: string | null;
  /** Why nothing is drawn against the benchmark; it can pass, so alerts and exports keep it. */
  benchmarkNote: string | null;
}

export function parseCompute(body: unknown): ComputeData {
  if (!isRecord(body)) throw new Error('Unexpected compute response');
  const field = fieldsOf<Schemas['ComputeResponse']>(body);
  const time = field('time');
  const outputs = field('outputs');
  const params = field('params');
  if (!Array.isArray(time) || !isRecord(outputs) || !isRecord(params)) {
    throw new Error('Unexpected compute response');
  }
  const parsed: Record<string, (number | null)[]> = {};
  for (const [name, values] of Object.entries(outputs)) {
    if (!Array.isArray(values) || values.length !== time.length) {
      throw new Error(`Unexpected values for output ${name}`);
    }
    parsed[name] = (values as unknown[]).map(numOrNull);
  }
  return {
    id: str(field('id'), 'id'),
    params: Object.fromEntries(Object.entries(params).filter(([, v]) => isParamValue(v))) as Params,
    time: (time as unknown[]).filter(
      (t): t is string | number => typeof t === 'string' || typeof t === 'number',
    ),
    outputs: parsed,
    warmup: Number(field('warmup')),
    displayShift: Number(field('display_shift') ?? 0),
    offsets: numberRecord(field('offsets')),
    note: typeof field('note') === 'string' ? (field('note') as string) : null,
    benchmarkNote:
      typeof field('benchmark_note') === 'string' ? (field('benchmark_note') as string) : null,
  };
}

/** Values of `data` placed on `bars` by time; bars the response does not cover get null. */
export function alignToBars(
  bars: readonly Bar[],
  data: ComputeData,
): Record<string, (number | null)[]> {
  const index = new Map<string | number, number>();
  data.time.forEach((t, i) => index.set(t, i));
  const at = bars.map((bar) => index.get(bar.time));
  const out: Record<string, (number | null)[]> = {};
  for (const [name, values] of Object.entries(data.outputs)) {
    out[name] = at.map((i) => (i === undefined ? null : (values[i] ?? null)));
  }
  return out;
}

export interface SeriesQuery {
  symbol: string;
  interval: Interval;
  adjusted: boolean;
  transform: BarTransform;
  /** The chart's extended-hours bars: the values must sit on the same bars. */
  extended?: boolean;
}

export interface ComputeRequestBody {
  symbol: string;
  interval: Interval;
  id: string;
  params: Params;
  start: number;
  end: number;
  adjusted: boolean;
  transform: BarTransform;
  extended?: boolean;
  /** LP8: computed on this longer interval's bars, shown on the chart's. */
  indicator_interval?: HigherInterval;
}

/** The intervals an indicator can take besides the chart's (LP8, ADR 0160), shortest first. */
export const HIGHER_INTERVALS = ['1h', '4h', '1D', '1W', '1M'] as const satisfies Interval[];
export type HigherInterval = (typeof HIGHER_INTERVALS)[number];

export function isHigherInterval(value: unknown): value is HigherInterval {
  return HIGHER_INTERVALS.some((iv) => iv === value);
}

/** `a`'s bars are longer than `b`'s (a month as 31 days, as the backend orders them). */
export const longerInterval = (a: Interval, b: Interval): boolean =>
  intervalSeconds(a) > intervalSeconds(b);

/** Values over exactly the loaded bars; the backend adds the warm-up history (lookback). With
 *  `higher` (LP8), on that interval's bars, each chart bar showing the last one closed by then. */
export function computeBody(
  series: SeriesQuery,
  bars: readonly Bar[],
  id: string,
  params: Params,
  higher?: HigherInterval,
): ComputeRequestBody | null {
  const first = bars[0];
  const last = bars[bars.length - 1];
  if (first === undefined || last === undefined) return null;
  return {
    ...series,
    id,
    params,
    start: barSeconds(first.time),
    end: barSeconds(last.time),
    ...(higher === undefined ? {} : { indicator_interval: higher }),
  };
}

export interface ComputeResult {
  data: ComputeData | undefined;
  error: Error | null;
  isFetching: boolean;
}

// Module-level, so TanStack can keep the combined array stable while no query changes.
function toComputeResults(
  results: readonly { data: ComputeData | undefined; error: Error | null; isFetching: boolean }[],
): ComputeResult[] {
  return results.map((r) => ({ data: r.data, error: r.error, isFetching: r.isFetching }));
}

/** A request of one chart instance (`uid`); null = nothing to compute yet. */
export interface InstanceRequest {
  uid: string;
  body: ComputeRequestBody | null;
}

const sameData = (a: ComputeRequestBody, b: ComputeRequestBody) =>
  a.symbol === b.symbol &&
  a.interval === b.interval &&
  a.adjusted === b.adjusted &&
  a.transform === b.transform &&
  (a.extended ?? false) === (b.extended ?? false) &&
  a.indicator_interval === b.indicator_interval;

/**
 * One compute query per chart instance, keyed by its uid. While a new request loads (the minute
 * refresh, an older page, a length edit), the instance's last values on the same data set stay, so
 * the line does not blink; on another symbol, interval or hours they would sit on the wrong bars.
 */
export function useIndicatorComputes(requests: readonly InstanceRequest[]): ComputeResult[] {
  const client = useQueryClient();
  return useQueries({
    queries: requests.map(({ uid, body }) => ({
      queryKey: ['indicator', uid, body],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        apiPost('/indicators/compute', body, parseCompute, { signal }),
      enabled: body !== null,
      // A function: looked up only while the instance has no data, not on every render.
      placeholderData: () =>
        body === null
          ? undefined
          : (newestData(client, ['indicator', uid], (key) => {
              const asked = key[2] as ComputeRequestBody | null;
              return asked !== null && sameData(asked, body);
            }) as ComputeData | undefined),
      staleTime: 60_000,
      retry: 1,
    })),
    combine: toComputeResults,
  });
}
