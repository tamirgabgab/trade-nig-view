import { useMemo } from 'react';

import type { Bar, Interval } from '../api/bars.ts';
import {
  alignToBars,
  computeBody,
  effectiveParams,
  instanceLabel,
  isActive,
  longerInterval,
  useIndicatorComputes,
  useIndicatorList,
  type ComputeData,
  type HigherInterval,
  type IndicatorInfo,
  type InstanceRequest,
  type OutputInfo,
  type Params,
  type SeriesQuery,
} from '../api/indicators.ts';
import type { IndicatorLine } from '../chart/ChartEngine.ts';
import type { IndicatorInstance, OutputLineStyle } from '../store/indicatorStore.ts';

export interface OutputView {
  name: string;
  label: string;
  plot: OutputInfo['plot'];
  /** Extra colours by role (markers: `up`, `down`). */
  style: Record<string, string>;
  color: string;
  lineWidth: number;
  /** The dash chosen on the panel (DEF10); undefined: the registry's (`style.line_style`). */
  lineStyle: OutputLineStyle | undefined;
  /** Off: this output is not drawn (DEF10, its own Visible on the panel). */
  shown: boolean;
  /** One value per loaded bar (null = no value). */
  values: (number | null)[];
  /** Bars the chart draws the values to the left of their bar (pivots: confirmed later). */
  displayShift: number;
  /** Values drawn past the last bar (an output drawn `k` bars right: its last `k` values). */
  ahead: (number | null)[];
  /** Bars the values are drawn from their own bar (ADR 0177): `values` are already moved. */
  offset: number;
  /** A rule may read it (the registry's `readable`). */
  readable: boolean;
}

/** Everything the legend, settings panel and chart need about one indicator instance. */
export interface IndicatorView {
  instance: IndicatorInstance;
  /** Undefined while the registry loads, or if the backend no longer has this indicator. */
  spec: IndicatorInfo | undefined;
  params: Params;
  label: string;
  outputs: OutputView[];
  error: Error | null;
  isFetching: boolean;
  /** Why nothing is drawn although nothing failed (LP8: a chart at or past its interval). */
  note: string | null;
  /** Why nothing is drawn against the benchmark (it can pass: not a reason to leave it out). */
  benchmarkNote: string | null;
}

/**
 * The outputs a rule (an alert) may read, each at its own bar: not markers or a background, not
 * an output no rule may read, and not one drawn off its bar (Ichimoku's spans: their drawn values
 * are another bar's; the cloud under the bar is `cloud_a` / `cloud_b`, drawn nowhere but read).
 */
export function ruleOutputs(view: IndicatorView): OutputView[] {
  return view.outputs.filter(
    (o) => o.plot !== 'markers' && o.plot !== 'background' && o.readable && o.offset === 0,
  );
}

/** Outputs with a value per bar (legend values, style rows); markers and background tints (their
 *  colours are the style's up / down, the value only a code) have neither. */
export function valueOutputs(view: IndicatorView): OutputView[] {
  return view.outputs.filter(
    (output) =>
      output.plot !== 'markers' && output.plot !== 'background' && output.style.display !== 'none',
  );
}

const NO_VALUES: Record<string, (number | null)[]> = {};
const EMPTY: (number | null)[] = [];
const NO_LEVELS: readonly number[] = [];

type Aligned = Record<string, (number | null)[]>;
const alignedCache = new WeakMap<ComputeData, { bars: readonly Bar[]; aligned: Aligned }>();

/** `alignToBars`, memoised per response and bars: a colour change must not re-send line data. */
function aligned(bars: readonly Bar[], data: ComputeData): Aligned {
  const hit = alignedCache.get(data);
  if (hit?.bars === bars) return hit.aligned;
  const value = alignToBars(bars, data);
  alignedCache.set(data, { bars, aligned: value });
  return value;
}

/**
 * `values` (one per bar) as drawn `offset` bars right (> 0) or left (< 0) of their bar: the value
 * of bar `i - offset` on bar `i`, and the values that land past the last bar (ADR 0177).
 */
export function offsetValues(values: (number | null)[], offset: number): Drawn {
  if (offset === 0) return { values, ahead: EMPTY };
  const n = values.length;
  const k = Math.min(Math.abs(offset), n);
  const gap: (number | null)[] = Array.from({ length: k }, () => null);
  return offset > 0
    ? { values: [...gap, ...values.slice(0, n - k)], ahead: values.slice(n - k) }
    : { values: [...values.slice(k), ...gap], ahead: EMPTY };
}

interface Drawn {
  values: (number | null)[];
  ahead: (number | null)[];
}
const drawnCache = new WeakMap<(number | null)[], Map<number, Drawn>>();

/** `offsetValues`, memoised per values and offset: a colour change must not re-send line data. */
function drawn(values: (number | null)[], offset: number): Drawn {
  let byOffset = drawnCache.get(values);
  if (byOffset === undefined) {
    byOffset = new Map();
    drawnCache.set(values, byOffset);
  }
  let hit = byOffset.get(offset);
  if (hit === undefined) {
    hit = offsetValues(values, offset);
    byOffset.set(offset, hit);
  }
  return hit;
}

const DASHED = new WeakMap<Record<string, string>, Map<OutputLineStyle, Record<string, string>>>();

/** The registry's style with the dash chosen on the panel: the same object while neither changes,
 *  since ChartEngine re-sets a series' data when its style object is a new one. */
export function dashedStyle(
  style: Record<string, string>,
  lineStyle: OutputLineStyle | undefined,
): Record<string, string> {
  if (lineStyle === undefined) return style;
  let byDash = DASHED.get(style);
  if (byDash === undefined) {
    byDash = new Map();
    DASHED.set(style, byDash);
  }
  let merged = byDash.get(lineStyle);
  if (merged === undefined) {
    merged = { ...style, line_style: lineStyle };
    byDash.set(lineStyle, merged);
  }
  return merged;
}

const STEPPED = new WeakMap<Record<string, string>, Record<string, string>>();

/** The registry's style drawn as steps (LP8: a longer interval's value holds until its next bar
 *  closes); the same object each time, as ChartEngine re-sets data on a new style object. */
function steppedStyle(style: Record<string, string>): Record<string, string> {
  let stepped = STEPPED.get(style);
  if (stepped === undefined) {
    stepped = { ...style, line_type: 'step' };
    STEPPED.set(style, stepped);
  }
  return stepped;
}

/** How an instance's own interval (LP8) applies on a chart of `chart`: `higher` computed on it,
 *  `chart` on the chart's bars (none, an equal one, or an indicator that takes no other), `none`
 *  not drawn (the chart's bars are longer). */
export function intervalUse(
  spec: IndicatorInfo | undefined,
  interval: HigherInterval | undefined,
  chart: Interval | undefined,
): 'higher' | 'chart' | 'none' {
  if (interval === undefined || chart === undefined || spec?.higherInterval === false) {
    return 'chart';
  }
  if (longerInterval(interval, chart)) return 'higher';
  return longerInterval(chart, interval) ? 'none' : 'chart';
}

/**
 * A chart's indicator `instances` with their values on `bars`. `series` is the data set the
 * bars come from; null before the first bars. `upTo` bars are shown (a replay's cursor): each
 * output is cut there BEFORE it is moved by its offset, so a line drawn back (Ichimoku's lagging
 * span) or ahead never shows a value past the cursor.
 */
export function useChartIndicators(
  series: SeriesQuery | null,
  bars: readonly Bar[],
  instances: readonly IndicatorInstance[],
  upTo: number = bars.length,
): { views: IndicatorView[]; lines: IndicatorLine[]; registryMissing: boolean } {
  const registry = useIndicatorList();
  const specs = registry.data;
  const chartInterval = series?.interval;

  const requests = useMemo(
    () =>
      instances.map((instance): InstanceRequest => {
        const spec = specs?.find((s) => s.id === instance.id);
        const use = intervalUse(spec, instance.interval, chartInterval);
        return {
          uid: instance.uid,
          body:
            spec === undefined || series === null || use === 'none'
              ? null
              : computeBody(
                  series,
                  bars,
                  spec.id,
                  effectiveParams(spec, instance.params),
                  use === 'higher' ? instance.interval : undefined,
                ),
        };
      }),
    [instances, specs, series, bars, chartInterval],
  );
  const results = useIndicatorComputes(requests);

  const views = useMemo(
    () =>
      instances.map((instance, i): IndicatorView => {
        const spec = specs?.find((s) => s.id === instance.id);
        const use = intervalUse(spec, instance.interval, chartInterval);
        const result = use === 'none' ? undefined : results[i];
        const params =
          spec === undefined ? instance.params : effectiveParams(spec, instance.params);
        const values = result?.data === undefined ? NO_VALUES : aligned(bars, result.data);
        const own = spec?.higherInterval === false ? undefined : instance.interval;
        const active =
          spec === undefined ? [] : spec.outputs.filter((o) => isActive(spec, o, params));
        const outputs = active.map((output) => {
          const style = instance.styles[output.name];
          const raw = values[output.name] ?? EMPTY;
          const offset = result?.data?.offsets[output.name] ?? 0;
          const shown = drawn(upTo < raw.length ? raw.slice(0, upTo) : raw, offset);
          return {
            name: output.name,
            label: output.label,
            plot: output.plot,
            style:
              use === 'higher' && output.plot === 'line'
                ? steppedStyle(output.style)
                : output.style,
            color: style?.color ?? output.color,
            lineWidth: style?.lineWidth ?? output.lineWidth,
            lineStyle: style?.lineStyle,
            shown: style?.visible !== false,
            values: shown.values,
            ahead: shown.ahead,
            offset,
            readable: output.readable,
            displayShift: result?.data?.displayShift ?? 0,
          };
        });
        const label = spec === undefined ? instance.id.toUpperCase() : instanceLabel(spec, params);
        return {
          instance,
          spec,
          params,
          label: own === undefined ? label : `${label} (${own})`,
          outputs,
          error: result?.error ?? null,
          isFetching: result?.isFetching ?? false,
          note:
            use === 'none' && own !== undefined
              ? `Needs a chart shorter than ${own}`
              : (result?.data?.note ?? null),
          benchmarkNote: result?.data?.benchmarkNote ?? null,
        };
      }),
    [instances, specs, results, bars, chartInterval, upTo],
  );

  const lines = useMemo(
    () =>
      views.flatMap((view) =>
        view.outputs.map((output, i): IndicatorLine => ({
          key: `${view.instance.uid}:${output.name}`,
          group: view.instance.uid,
          output: output.name,
          ownPane: view.spec?.overlay === false,
          plot: output.plot,
          values: output.values,
          color: output.color,
          lineWidth: output.lineWidth,
          visible: view.instance.visible && output.shown,
          style: dashedStyle(output.style, output.lineStyle),
          displayShift: output.displayShift,
          ahead: output.ahead,
          levels: i === 0 ? (view.spec?.levels ?? NO_LEVELS) : NO_LEVELS,
          levelFill: i === 0 ? (view.spec?.levelFill ?? null) : null,
        })),
      ),
    [views],
  );

  return { views, lines, registryMissing: registry.isError };
}
