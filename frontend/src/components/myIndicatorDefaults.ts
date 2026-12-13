import type { HigherInterval, IndicatorInfo, OutputInfo, Params } from '../api/indicators.ts';
import { validParam } from '../store/chartDefaults.ts';
import { withInterval, type OutputLineStyle, type OutputStyle } from '../store/indicatorStore.ts';
import { useMyDefaults, type IndicatorDefault } from '../store/myDefaultsStore.ts';

/**
 * My indicators (DEF10, ADR 0139): an indicator's my default is a layer above the registry, copied
 * into an indicator when it is added (never read when drawing, so a saved layout and the default
 * chart never move). It holds only what differs from the registry; what the registry no longer
 * takes (a param removed or out of its limits, an output it no longer draws) is dropped quietly.
 */

/** A line style's name on a form. */
export const DASH_LABELS = { solid: 'Solid', dashed: 'Dashed', dotted: 'Dotted' } as const;

const NONE: IndicatorDefault = { params: {}, styles: {} };

/** The registry's dash of an output (a line's `style.line_style`, solid when it has none). */
export const registryDash = (output: OutputInfo): OutputLineStyle =>
  output.style['line_style'] === 'dashed' || output.style['line_style'] === 'dotted'
    ? output.style['line_style']
    : 'solid';

/** `mine` as the registry takes it now. */
export function checked(spec: IndicatorInfo, mine: IndicatorDefault): IndicatorDefault {
  const params: Params = {};
  for (const [name, value] of Object.entries(mine.params)) {
    const p = spec.params.find((q) => q.name === name);
    if (p !== undefined && validParam(p, value)) params[name] = value;
  }
  const styles: Record<string, OutputStyle> = {};
  for (const [name, style] of Object.entries(mine.styles)) {
    const output = spec.outputs.find((o) => o.name === name);
    if (output === undefined) continue;
    const { lineStyle, ...rest } = style;
    styles[name] = output.plot === 'line' && lineStyle !== undefined ? style : rest;
  }
  const interval = spec.higherInterval ? mine.interval : undefined;
  return { params, styles, ...withInterval(interval) };
}

/** My default of `spec` (nothing saved: none), as the registry takes it now. */
export function mineFor(spec: IndicatorInfo): IndicatorDefault {
  const mine = useMyDefaults.getState().indicators[spec.id];
  return mine === undefined ? NONE : checked(spec, mine);
}

/** What `params` and `styles` change from the registry: the my default they save. */
export function differences(
  spec: IndicatorInfo,
  params: Params,
  styles: Record<string, OutputStyle>,
  interval?: HigherInterval,
): IndicatorDefault {
  const changed: Params = {};
  for (const p of spec.params) {
    const value = params[p.name];
    if (value !== undefined && value !== p.default && validParam(p, value)) changed[p.name] = value;
  }
  const kept: Record<string, OutputStyle> = {};
  for (const output of spec.outputs) {
    const s = styles[output.name];
    if (s === undefined) continue;
    const dash =
      output.plot === 'line' && s.lineStyle !== registryDash(output) ? s.lineStyle : undefined;
    const differs =
      s.color.toLowerCase() !== output.color.toLowerCase() ||
      s.lineWidth !== output.lineWidth ||
      dash !== undefined ||
      s.visible === false;
    if (differs) {
      kept[output.name] = {
        color: s.color,
        lineWidth: s.lineWidth,
        ...(dash === undefined ? {} : { lineStyle: dash }),
        ...(s.visible === false ? { visible: false } : {}),
      };
    }
  }
  // An interval only on one that takes it (a template may have put one on another).
  const own = spec.higherInterval ? interval : undefined;
  return { params: changed, styles: kept, ...withInterval(own) };
}

/** Whether `mine` holds anything (an empty one is the app's default). */
export const isSet = (mine: IndicatorDefault): boolean =>
  Object.keys(mine.params).length > 0 ||
  Object.keys(mine.styles).length > 0 ||
  mine.interval !== undefined;
