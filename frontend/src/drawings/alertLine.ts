/**
 * A drawing's line for its alert (LP5, ADR 0154), as `app.analysis.drawing_line` computes it on the
 * server: straight in bar index (`timeToLogical`) and in price, or in log price on a log chart. Used
 * to show where the line is on the last bar; the server's check is the one that rings.
 */
import { timeToLogical } from './anchors.ts';
import type { Drawing, DrawingType } from './types.ts';

/** The drawings an alert can follow. */
export const ALERTABLE: ReadonlySet<DrawingType> = new Set([
  'horizontal_line',
  'horizontal_ray',
  'trend_line',
  'ray',
  'extended_line',
  'parallel_channel',
  'rectangle',
]);

export type Edge = 'upper' | 'lower';

/**
 * The line's price at bar index `x` on bar opens `times`; for a rectangle, its [low, high];
 * null outside its span, or for a line it cannot follow (no slope, a ray into the past).
 */
export function levelAt(
  drawing: Drawing,
  times: readonly number[],
  x: number,
  log: boolean,
  edge: Edge | null,
): number | [number, number] | null {
  const xs = drawing.points.map((p) => timeToLogical(times, p.time));
  const ps = drawing.points.map((p) => p.price);
  const [xa = NaN, xb = NaN, xc = NaN] = xs;
  const [pa = NaN, pb = NaN, pc = NaN] = ps;
  if (Number.isNaN(xa)) return null;
  if (drawing.type === 'rectangle') {
    const inside = x >= Math.min(xa, xb) && x <= Math.max(xa, xb);
    return inside ? [Math.min(pa, pb), Math.max(pa, pb)] : null;
  }
  const y = (p: number) => (log ? Math.log(p) : p);
  const price = (v: number) => (log ? Math.exp(v) : v);
  if (drawing.type === 'horizontal_line') return pa;
  if (drawing.type === 'horizontal_ray') return x >= xa ? pa : null;
  if (xa === xb || (drawing.type === 'ray' && xb < xa)) return null;
  const slope = (y(pb) - y(pa)) / (xb - xa);
  let ya = y(pa);
  if (drawing.type === 'parallel_channel') {
    const shift = y(pc) - (ya + slope * (xc - xa));
    if (shift > 0 === (edge === 'upper')) ya += shift;
  }
  const start = drawing.type === 'extended_line' ? -Infinity : Math.min(xa, xb);
  const end =
    drawing.type === 'trend_line' || drawing.type === 'parallel_channel'
      ? Math.max(xa, xb)
      : Infinity;
  const from = drawing.type === 'ray' ? xa : start;
  return x < from || x > end ? null : price(ya + slope * (x - xa));
}
