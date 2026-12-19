import { useEffect, useState, type PointerEvent } from 'react';

/** A drag shorter than this (px) is a click, not a zoom. */
const DRAG_PX = 6;
/** The wheel's zoom step: in by 0.8 of the window, out by 1.25. */
const WHEEL_IN = 0.8;

/** The pointer's px in the SVG's own units (it may be drawn at another size). */
function pxOf(clientX: number, svg: SVGSVGElement, width: number): number {
  const box = svg.getBoundingClientRect();
  return ((clientX - box.left) / Math.max(box.width, 1)) * width;
}

/** The plot's box inside the SVG, in px. */
export interface Plot {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export interface PageChartView {
  /** The plot's box for the visible window (its gutter fits the window's tick labels). */
  plot: Plot;
  /** The visible window of the x domain (the whole domain until zoomed). */
  from: number;
  to: number;
  zoomed: boolean;
  reset: () => void;
  /** A domain value to its x in px, over the visible window. */
  x: (value: number) => number;
  /** The domain value under the pointer; null: none. */
  hover: number | null;
  /** A zoom being dragged, its two ends in px; null: none. */
  drag: [number, number] | null;
  /** The SVG's handlers: the pointer reads and drags; Ctrl (or ⌘) and the wheel zoom. */
  svg: {
    ref: (element: SVGSVGElement | null) => void;
    onPointerDown: (event: PointerEvent<SVGSVGElement>) => void;
    onPointerMove: (event: PointerEvent<SVGSVGElement>) => void;
    onPointerUp: (event: PointerEvent<SVGSVGElement>) => void;
    onPointerLeave: () => void;
    onPointerCancel: () => void;
    onLostPointerCapture: () => void;
  };
}

/**
 * The page charts' x window, pointer and zoom (UT6, ADR 0193): `domain` is the x axis in the
 * chart's own unit (an index, a day, a month, a year), `width` and `plot` its box in px. A drag
 * across the plot zooms to that range and the wheel with Ctrl (or ⌘) held zooms around the pointer
 * (a plain wheel still scrolls the page); `reset` shows the whole domain again, as does new data.
 * `zoom: false` keeps the pointer only. The chart draws its own marks with `x`. `plot` may be a
 * function of the visible window, for a value axis whose labels (and so its gutter) follow it.
 * `data` names the series beyond their domain (a re-run over the same bars has new values;
 * shortcut: the charts pass their last values, so a re-run that changes only the middle keeps its zoom).
 */
export function usePageChart({
  domain,
  width,
  plot,
  zoom = true,
  data = '',
}: {
  domain: readonly [number, number];
  width: number;
  plot: Plot | ((from: number, to: number) => Plot);
  zoom?: boolean;
  data?: string;
}): PageChartView {
  const [d0, d1] = domain;
  // A zoom belongs to the data it was made on: new data shows its whole domain.
  const [zoomed, setZoomed] = useState<{ on: string; window: [number, number] } | null>(null);
  const key = `${String(d0)}:${String(d1)}:${data}`;
  const window = zoomed?.on === key ? zoomed.window : null;
  const [hover, setHover] = useState<number | null>(null);
  const [drag, setDrag] = useState<[number, number] | null>(null);
  const [element, setElement] = useState<SVGSVGElement | null>(null);
  const [from, to] = window ?? [d0, d1];
  const box = typeof plot === 'function' ? plot(from, to) : plot;
  const inner = Math.max(width - box.left - box.right, 1);
  const span = to - from || 1;
  const x = (value: number) => box.left + ((value - from) / span) * inner;
  /** A px offset in the SVG to its domain value, clamped to the window. */
  const valueAt = (px: number) => from + Math.min(Math.max((px - box.left) / inner, 0), 1) * span;
  const show = (a: number, b: number) => {
    const lo = Math.max(Math.min(a, b), d0);
    const hi = Math.min(Math.max(a, b), d1);
    // The whole domain is no zoom; a window too narrow to draw stays where it was.
    if (hi - lo >= d1 - d0) setZoomed(null);
    else if (hi - lo > (d1 - d0) * 1e-3) setZoomed({ on: key, window: [lo, hi] });
  };

  // The wheel needs a listener that is not passive to keep the page from zooming or scrolling;
  // it is set again whenever the window moves, so it always zooms the window shown.
  useEffect(() => {
    if (element === null || !zoom) return;
    const onWheel = (event: WheelEvent) => {
      if (!(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      const centre = valueAt(pxOf(event.clientX, element, width));
      const factor = event.deltaY > 0 ? 1 / WHEEL_IN : WHEEL_IN;
      show(centre - (centre - from) * factor, centre + (to - centre) * factor);
    };
    element.addEventListener('wheel', onWheel, { passive: false });
    return () => {
      element.removeEventListener('wheel', onWheel);
    };
  });

  return {
    plot: box,
    from,
    to,
    zoomed: window !== null,
    reset: () => {
      setZoomed(null);
    },
    x,
    hover,
    drag,
    svg: {
      ref: setElement,
      onPointerDown: (event) => {
        if (!zoom || event.button !== 0) return;
        const px = pxOf(event.clientX, event.currentTarget, width);
        if (px < box.left || px > width - box.right) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        setDrag([px, px]);
      },
      onPointerMove: (event) => {
        const px = pxOf(event.clientX, event.currentTarget, width);
        setHover(valueAt(px));
        if (drag !== null) setDrag([drag[0], Math.min(Math.max(px, box.left), width - box.right)]);
      },
      onPointerUp: (event) => {
        if (drag === null) return;
        event.currentTarget.releasePointerCapture(event.pointerId);
        const [a, b] = drag;
        setDrag(null);
        if (Math.abs(b - a) >= DRAG_PX) show(valueAt(a), valueAt(b));
      },
      onPointerLeave: () => {
        setHover(null);
      },
      // A drag the browser took back (another window, the system's gesture) is no zoom.
      onPointerCancel: () => {
        setDrag(null);
      },
      onLostPointerCapture: () => {
        setDrag(null);
      },
    },
  };
}

/** The index nearest a domain value of an index axis, inside `[0, n - 1]`; null: none. */
export const nearest = (value: number | null, n: number): number | null =>
  value === null || n === 0 ? null : Math.min(Math.max(Math.round(value), 0), n - 1);

/** The items drawn in the window `[from, to]` of an x axis, `at` their ascending x: those inside
 *  and one either side, whose segment crosses the edge (for the value axis' range). */
export const around = <T>(items: readonly T[], at: (item: T) => number, from: number, to: number) =>
  items.filter((item, i) => at(items[i + 1] ?? item) >= from && at(items[i - 1] ?? item) <= to);

/** The index of the x nearest `value` (ascending or not); null: none. */
export function closest(xs: readonly number[], value: number | null): number | null {
  if (value === null || xs.length === 0) return null;
  let best = 0;
  xs.forEach((x, i) => {
    if (Math.abs(x - value) < Math.abs((xs[best] ?? x) - value)) best = i;
  });
  return best;
}
