import { useMemo } from 'react';

import type { Bar } from '../api/bars.ts';
import {
  alignToBars,
  computeBody,
  effectiveParams,
  instanceLabel,
  isActive,
  useIndicatorComputes,
  useIndicatorList,
  type ComputeData,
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

/**
 * A chart's indicator `instances` with their values on `bars`. `series` is the data set the
 * bars come from; null before the first bars.
 */
export function useChartIndicators(
  series: SeriesQuery | null,
  bars: readonly Bar[],
  instances: readonly IndicatorInstance[],
): { views: IndicatorView[]; lines: IndicatorLine[]; registryMissing: boolean } {
  const registry = useIndicatorList();
  const specs = registry.data;

  const requests = useMemo(
    () =>
      instances.map((instance): InstanceRequest => {
        const spec = specs?.find((s) => s.id === instance.id);
        return {
          uid: instance.uid,
          body:
            spec === undefined || series === null
              ? null
              : computeBody(series, bars, spec.id, effectiveParams(spec, instance.params)),
        };
      }),
    [instances, specs, series, bars],
  );
  const results = useIndicatorComputes(requests);

  const views = useMemo(
    () =>
      instances.map((instance, i): IndicatorView => {
        const spec = specs?.find((s) => s.id === instance.id);
        const result = results[i];
        const params =
          spec === undefined ? instance.params : effectiveParams(spec, instance.params);
        const values = result?.data === undefined ? NO_VALUES : aligned(bars, result.data);
        const active =
          spec === undefined ? [] : spec.outputs.filter((o) => isActive(spec, o, params));
        const outputs = active.map((output) => {
          const style = instance.styles[output.name];
          return {
            name: output.name,
            label: output.label,
            plot: output.plot,
            style: output.style,
            color: style?.color ?? output.color,
            lineWidth: style?.lineWidth ?? output.lineWidth,
            lineStyle: style?.lineStyle,
            shown: style?.visible !== false,
            values: values[output.name] ?? EMPTY,
            displayShift: result?.data?.displayShift ?? 0,
          };
        });
        return {
          instance,
          spec,
          params,
          label: spec === undefined ? instance.id.toUpperCase() : instanceLabel(spec, params),
          outputs,
          error: result?.error ?? null,
          isFetching: result?.isFetching ?? false,
        };
      }),
    [instances, specs, results, bars],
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
          levels: i === 0 ? (view.spec?.levels ?? NO_LEVELS) : NO_LEVELS,
          levelFill: i === 0 ? (view.spec?.levelFill ?? null) : null,
        })),
      ),
    [views],
  );

  return { views, lines, registryMissing: registry.isError };
}
