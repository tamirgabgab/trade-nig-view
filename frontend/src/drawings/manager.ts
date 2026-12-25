import type { StoreApi } from 'zustand';

import { isBareKeyOutsideField } from '../components/keyTarget.ts';
import type { DrawingState } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import {
  TRADE_PLAN_DEFAULTS,
  useMyDefaults,
  type DrawingDefault,
} from '../store/myDefaultsStore.ts';
import { DEFAULT_FIB_LEVELS } from './fib.ts';
import { snapAngle } from './geometry.ts';
import { CLICK_SLOP, hitTest, type Hit, type Size } from './shapes.ts';
import { magnetPrice } from './snap.ts';
import {
  DEFAULT_STYLE,
  POINT_COUNT,
  type Anchor,
  type Drawing,
  type DrawingType,
  type DrawingView,
  type Point,
} from './types.ts';

/** What the manager needs from the chart (ChartEngine implements it). */
export interface ChartSurface {
  element(): HTMLElement;
  project(anchor: Anchor): Point | null;
  unproject(point: Point): { anchor: Anchor; logical: number } | null;
  barAt(
    logical: number,
  ): { time: string | number; open: number; high: number; low: number; close: number } | undefined;
  priceToY(price: number): number | null;
  paneSize(): Size;
  setPanZoom(enabled: boolean): void;
  setDrawings(view: DrawingView): void;
  /** Fill the chart with the box between two pane points (the Zoom in tool). */
  zoomTo(a: Point, b: Point): void;
  /** What else on the pane is dragged, where no drawing is (the cursors, the alert lines). */
  readonly grips?: readonly PaneGrip[];
}

/** Something on the price pane, not a drawing, that the pointer drags (QW3). */
export interface PaneGrip {
  /** The pointer over it. */
  readonly pointer: 'ns-resize' | 'ew-resize';
  /** Lock all drawings holds it too. */
  readonly locks: boolean;
  /** Something at `p` drags. */
  grips(p: Point): boolean;
  /** Take it (false: nothing there drags). */
  grab(p: Point): boolean;
  move(p: Point): void;
  /** Let go: keep the move, or put it back. */
  drop(keep: boolean): void;
}

export interface DrawingCallbacks {
  /** A modal dialog is open, or a click picks the replay start: input is not for drawings. */
  blocked: () => boolean;
  /** Double-click on a drawing, or a new text label: open its settings panel. */
  openSettings: (id: string) => void;
  /** A drawing was deleted (Del): offer Undo. */
  removed: (label: string, undo: () => void) => void;
  /** Del or the eraser: removes the drawing its own way (asking first, LP5's alerts); without
   *  it the drawing goes at once, with `removed`'s Undo. */
  erase?: (id: string) => void;
  /** A new drawing was finished (a Statistics range opens its panel). */
  created?: (drawing: Drawing) => void;
}

/** Line tools that Shift snaps to 45 degrees. */
const ANGLE_TOOLS: ReadonlySet<DrawingType> = new Set([
  'trend_line',
  'ray',
  'extended_line',
  'parallel_channel',
]);

export const TOOL_LABELS: Record<DrawingType, string> = {
  trend_line: 'Trend line',
  ray: 'Ray',
  extended_line: 'Extended line',
  horizontal_line: 'Horizontal line',
  horizontal_ray: 'Horizontal ray',
  vertical_line: 'Vertical line',
  rectangle: 'Rectangle',
  text: 'Text',
  fib_retracement: 'Fib retracement',
  fib_extension: 'Trend-based Fib extension',
  parallel_channel: 'Parallel channel',
  price_range: 'Price range',
  date_range: 'Date range',
  date_price_range: 'Date and price range',
  return_range: 'Return',
  stats_range: 'Statistics',
  volume_profile: 'Volume profile',
  trade_plan: 'Trade plan',
  icon: 'Icon',
  xabcd: 'XABCD pattern',
  abcd: 'ABCD pattern',
  head_shoulders: 'Head and shoulders',
};

/** Thin lines for the tools whose look comes from fills and labels. */
const THIN: ReadonlySet<DrawingType> = new Set([
  'rectangle',
  'fib_retracement',
  'fib_extension',
  'price_range',
  'date_range',
  'date_price_range',
  'return_range',
  'stats_range',
  'volume_profile',
  'trade_plan',
]);

function defaultProps(type: DrawingType): Drawing['props'] {
  switch (type) {
    case 'text':
      return { text: 'Text', font_size: 14 };
    case 'rectangle':
      return { fill: true };
    case 'fib_retracement':
    case 'fib_extension':
      return { levels: DEFAULT_FIB_LEVELS.map((level) => ({ ...level })) };
    case 'return_range':
      return { unit: 'year' };
    case 'stats_range':
      return { returns: 'log', basis: 'close' };
    case 'trade_plan':
      return { ...(useMyDefaults.getState().trade_plan ?? TRADE_PLAN_DEFAULTS) };
    case 'icon':
      return { icon: 'arrow-up', icon_size: 28 };
    case 'volume_profile': {
      const { rows, valueAreaPct } = useSettingsStore.getState().chart.profile;
      return { rows, value_area_pct: valueAreaPct };
    }
    default:
      return {};
  }
}

/** The app's look of a new `type` drawing: its style, the rectangle's fill and the text's size. */
export function appDrawingDefault(type: DrawingType): DrawingDefault {
  const props = defaultProps(type);
  return {
    ...DEFAULT_STYLE,
    ...(THIN.has(type) ? { line_width: 1 } : {}),
    ...(props.fill === undefined ? {} : { fill: props.fill }),
    ...(props.font_size === undefined ? {} : { font_size: props.font_size }),
  };
}

/** A drawing's own look, in the shape of a tool's default. */
export function lookOf(d: Drawing): DrawingDefault {
  const app = appDrawingDefault(d.type);
  return {
    ...d.style,
    ...(app.fill === undefined ? {} : { fill: d.props.fill !== false }),
    ...(app.font_size === undefined ? {} : { font_size: d.props.font_size ?? app.font_size }),
  };
}

/** `d` with `look` put on it (the fields its tool has). */
export function withLook(d: Drawing, look: DrawingDefault): Drawing {
  // Only the fields its tool has: a drawing with another tool's prop is refused when saved.
  const app = appDrawingDefault(d.type);
  return {
    ...d,
    style: {
      line_color: look.line_color,
      line_width: look.line_width,
      line_style: look.line_style,
    },
    props: {
      ...d.props,
      ...(app.fill === undefined || look.fill === undefined ? {} : { fill: look.fill }),
      ...(app.font_size === undefined || look.font_size === undefined
        ? {}
        : { font_size: look.font_size }),
    },
  };
}

/** A new drawing of `type` at `points`, with the look last set by hand on the tool's drawings
 *  (SA1), else the tool's my default (DEF10, ADR 0139), else the app's style and props (`props`
 *  on top: the icon picked in the toolbar). The look is copied in, so changing it later never
 *  moves a drawing already on the chart. */
export function newDrawing(
  type: DrawingType,
  points: Anchor[],
  id: string,
  props: Drawing['props'] = {},
  last: Partial<Record<DrawingType, DrawingDefault>> = {},
): Drawing {
  const look = last[type] ?? useMyDefaults.getState().drawings[type] ?? appDrawingDefault(type);
  const drawing = withLook(
    {
      id,
      type,
      points,
      style: DEFAULT_STYLE,
      props: defaultProps(type),
      locked: false,
      hidden: false,
      z: 0,
      created_at: '',
      updated_at: '',
    },
    look,
  );
  return { ...drawing, props: { ...drawing.props, ...props } };
}

interface Creating {
  drawing: Drawing;
  /** Anchors placed by clicks so far (the rest follow the pointer). */
  placed: number;
  down: Point;
  dragged: boolean;
}

/** The Zoom in box being dragged: its first corner, and the box shown as a dashed rectangle. */
interface Zooming {
  start: Point;
  box: Drawing | null;
}

interface Dragging {
  id: string;
  hit: Hit;
  start: Point;
  original: Drawing;
}

/**
 * Drawing interaction on the chart: draw with the active tool (click-click or drag), hover,
 * select, move, resize by the handles, Shift for 45 degrees, the magnet, Del and Esc. Where no
 * drawing is, the cursors and the alert lines are dragged (`PaneGrip`). The state lives in the
 * drawing store; the manager turns pointer and key events into store changes and shows the store
 * (plus the drawing being drawn) on the chart.
 */
export class DrawingManager {
  private creating: Creating | null = null;
  private dragging: Dragging | null = null;
  private zooming: Zooming | null = null;
  /** The surface's grip has the pointer, until its button is up (after Esc too: no pan starts). */
  private held: PaneGrip | null = null;
  private shift = false;
  /** The primary button went down on the price pane (its release is ours). */
  private down = false;
  private readonly unsubscribe: () => void;

  constructor(
    private readonly surface: ChartSurface,
    private readonly store: StoreApi<DrawingState>,
    private readonly callbacks: DrawingCallbacks,
  ) {
    const el = surface.element();
    el.addEventListener('pointerdown', this.onPointerDown, true);
    el.addEventListener('pointermove', this.onPointerMove, true);
    el.addEventListener('pointerleave', this.onPointerLeave);
    el.addEventListener('dblclick', this.onDoubleClick, true);
    window.addEventListener('pointerup', this.onPointerUp, true);
    window.addEventListener('pointercancel', this.onPointerCancel, true);
    window.addEventListener('keydown', this.onKeyDown);
    window.addEventListener('keyup', this.onKeyUp);
    this.unsubscribe = store.subscribe((s) => {
      // Another tool or the cursor picked meanwhile (toolbar, Esc), or another symbol charted (the
      // drawings are unloaded, FL1): drop the half-drawn one.
      if (this.creating !== null && (s.symbol === null || s.tool !== this.creating.drawing.type)) {
        this.cancelCreating();
      }
      this.render();
    });
    this.render();
  }

  dispose(): void {
    this.letGo(false);
    if (this.creating !== null || this.dragging !== null || this.zooming !== null) {
      this.surface.setPanZoom(true);
    }
    const el = this.surface.element();
    el.removeEventListener('pointerdown', this.onPointerDown, true);
    el.removeEventListener('pointermove', this.onPointerMove, true);
    el.removeEventListener('pointerleave', this.onPointerLeave);
    el.removeEventListener('dblclick', this.onDoubleClick, true);
    window.removeEventListener('pointerup', this.onPointerUp, true);
    window.removeEventListener('pointercancel', this.onPointerCancel, true);
    window.removeEventListener('keydown', this.onKeyDown);
    window.removeEventListener('keyup', this.onKeyUp);
    this.unsubscribe();
  }

  /** Show the store's drawings plus the one being drawn. */
  render(): void {
    const s = this.store.getState();
    this.surface.setDrawings({
      drawings: s.drawings,
      selectedId: s.selectedId,
      hoverId: s.hoverId,
      draft: this.creating?.drawing ?? this.zooming?.box ?? null,
      hideAll: s.hideAll,
    });
  }

  // ---------------------------------------------------------------- geometry helpers

  /** Pointer position on the price pane, or null outside it (axes, other panes). */
  private local(event: MouseEvent): Point | null {
    const rect = this.surface.element().getBoundingClientRect();
    const p = { x: event.clientX - rect.left, y: event.clientY - rect.top };
    const { width, height } = this.surface.paneSize();
    return p.x >= 0 && p.x <= width && p.y >= 0 && p.y <= height ? p : null;
  }

  /** The anchor at `p` (with the magnet, and Shift's 45 degrees from `from`). */
  private anchorAt(p: Point, from: Point | null, type: DrawingType): Anchor | null {
    const at = this.shift && from !== null && ANGLE_TOOLS.has(type) ? snapAngle(from, p) : p;
    const hit = this.surface.unproject(at);
    if (hit === null) return null;
    const { magnet } = this.store.getState();
    const bar = this.surface.barAt(hit.logical);
    if (magnet === 'off' || bar === undefined) return hit.anchor;
    return {
      // The magnet also moves the anchor onto the bar's open time.
      time: typeof bar.time === 'number' ? bar.time : Date.parse(`${bar.time}T00:00:00Z`) / 1000,
      price: magnetPrice(hit.anchor.price, at.y, bar, magnet, (price) =>
        this.surface.priceToY(price),
      ),
    };
  }

  private pixels(drawing: Drawing): Point[] | null {
    const pts = drawing.points.map((a) => this.surface.project(a));
    return pts.some((p) => p === null) ? null : (pts as Point[]);
  }

  /** The top-most drawing under `p` (the selected one's handles first). */
  private hitAt(p: Point): { drawing: Drawing; hit: Hit } | null {
    const { drawings, selectedId, hideAll } = this.store.getState();
    if (hideAll) return null;
    const size = this.surface.paneSize();
    const selected = drawings.find((d) => d.id === selectedId);
    const order = [...drawings].reverse();
    if (selected !== undefined) order.unshift(selected);
    for (const drawing of order) {
      if (drawing.hidden) continue;
      const pts = this.pixels(drawing);
      if (pts === null) continue;
      const hit = hitTest(drawing, pts, p, size, drawing.id === selectedId, (price) =>
        this.surface.priceToY(price),
      );
      if (hit !== null) return { drawing, hit };
    }
    return null;
  }

  // ---------------------------------------------------------------- events

  private readonly onPointerDown = (event: PointerEvent): void => {
    if (event.button === 2) {
      this.pickForMenu(event);
      return;
    }
    if (event.button !== 0 || this.callbacks.blocked()) return;
    const p = this.local(event);
    const s = this.store.getState();
    // Outside the price pane, or before this symbol's drawings are loaded: not ours.
    if (p === null || s.symbol === null) return;
    this.down = true;

    if (s.pointerTool === 'eraser') {
      // The eraser removes the drawing under the click (with Undo), and stays on.
      const found = this.hitAt(p);
      if (found !== null && !s.lockAll && !found.drawing.locked) this.erase(found.drawing.id);
      return;
    }
    if (s.pointerTool === 'zoom') {
      this.zooming = { start: p, box: null };
      this.surface.setPanZoom(false);
      return;
    }

    if (s.tool !== null) {
      if (this.creating === null) {
        const anchor = this.anchorAt(p, null, s.tool);
        if (anchor === null) return;
        this.surface.setPanZoom(false);
        const id = crypto.randomUUID();
        const points = Array.from({ length: POINT_COUNT[s.tool] }, () => anchor);
        this.creating = {
          drawing: newDrawing(
            s.tool,
            points,
            id,
            s.tool === 'icon' ? { icon: s.iconName } : {},
            s.lastStyle,
          ),
          placed: 1,
          down: p,
          dragged: false,
        };
      } else {
        // The click places the next anchor where it is (also without a move first, e.g. touch).
        this.follow(this.creating, p);
        this.creating.placed += 1;
      }
      this.render();
      return;
    }

    const found = this.hitAt(p);
    if (found === null) {
      if (s.selectedId !== null) s.select(null);
      const grip = this.gripAt(p);
      if (grip?.grab(p) === true) {
        this.held = grip;
        this.surface.setPanZoom(false);
      }
      return;
    }
    s.select(found.drawing.id);
    if (!s.lockAll && !found.drawing.locked) {
      this.dragging = { id: found.drawing.id, hit: found.hit, start: p, original: found.drawing };
      this.surface.setPanZoom(false);
    }
  };

  private readonly onPointerMove = (event: PointerEvent): void => {
    this.shift = event.shiftKey;
    const p = this.local(event);
    const s = this.store.getState();
    const el = this.surface.element();

    if (this.creating !== null) {
      if (p === null) return;
      const { down } = this.creating;
      // Drawing by dragging: only while the button is held (moving between two clicks is not).
      if (this.down && Math.hypot(p.x - down.x, p.y - down.y) > CLICK_SLOP) {
        this.creating.dragged = true;
      }
      this.follow(this.creating, p);
      this.render();
      return;
    }

    if (this.dragging !== null) {
      if (p === null) return;
      this.drag(p);
      return;
    }

    if (this.held !== null) {
      if (p !== null) this.held.move(p);
      return;
    }

    if (this.zooming !== null) {
      if (p === null) return;
      const a = this.surface.unproject(this.zooming.start)?.anchor;
      const b = this.surface.unproject(p)?.anchor;
      if (a !== undefined && b !== undefined) {
        const box = newDrawing('rectangle', [a, b], 'zoom-box');
        this.zooming.box = {
          ...box,
          style: { ...box.style, line_style: 'dashed' },
          props: { fill: false },
        };
        this.render();
      }
      return;
    }

    if (s.pointerTool === 'zoom') {
      el.style.cursor = p === null ? '' : 'zoom-in';
      return;
    }

    if (s.tool !== null) {
      el.style.cursor = p === null ? '' : 'crosshair';
      return;
    }
    const found = p === null ? null : this.hitAt(p);
    s.hover(found?.drawing.id ?? null);
    const grip = p === null || s.pointerTool !== null ? undefined : this.gripAt(p);
    el.style.cursor =
      found === null
        ? (grip?.pointer ?? '')
        : s.pointerTool === 'eraser'
          ? 'pointer'
          : found.hit.kind === 'handle'
            ? 'pointer'
            : s.lockAll || found.drawing.locked
              ? 'default'
              : 'move';
  };

  /** What drags at `p` where no drawing is: the first one that has something there. */
  private gripAt(p: Point): PaneGrip | undefined {
    const locked = this.store.getState().lockAll;
    return this.surface.grips?.find((g) => !(locked && g.locks) && g.grips(p));
  }

  /** Move the anchors not placed yet to `p`. */
  private follow(creating: Creating, p: Point): void {
    const { drawing, placed } = creating;
    // Shift's 45 degrees apply to the line from the first anchor (not a channel's width).
    const first =
      placed < 2 ? this.surface.project(drawing.points[0] ?? { time: 0, price: 0 }) : null;
    const anchor = this.anchorAt(p, first, drawing.type);
    if (anchor === null) return;
    creating.drawing = {
      ...drawing,
      points: drawing.points.map((a, i) => (i < placed ? a : anchor)),
    };
  }

  private drag(p: Point): void {
    const drag = this.dragging;
    if (drag === null) return;
    const { original, hit, start } = drag;
    const pts = this.pixels(original);
    if (pts === null) return;
    let points: Anchor[] | null;
    if (hit.kind === 'handle') {
      // Shift's 45 degrees: from the other end of the line (a channel's width handle has none).
      const other = hit.index >= 2 ? null : (pts[hit.index === 0 ? 1 : 0] ?? null);
      const anchor = this.anchorAt(p, other, original.type);
      points =
        anchor === null ? null : original.points.map((a, i) => (i === hit.index ? anchor : a));
    } else {
      const dx = p.x - start.x;
      const dy = p.y - start.y;
      const moved = pts.map(
        (q) => this.surface.unproject({ x: q.x + dx, y: q.y + dy })?.anchor ?? null,
      );
      points = moved.some((a) => a === null) ? null : (moved as Anchor[]);
    }
    if (points !== null) {
      const next = points;
      this.store.getState().update(drag.id, (d) => ({ ...d, points: next }));
    }
  }

  private readonly onPointerUp = (event: PointerEvent): void => {
    // A release whose press was not on the pane (a toolbar click) is not ours.
    if (!this.down) return;
    this.down = false;
    if (this.zooming !== null) {
      const { start } = this.zooming;
      this.zooming = null;
      this.surface.setPanZoom(true);
      const rect = this.surface.element().getBoundingClientRect();
      const end = { x: event.clientX - rect.left, y: event.clientY - rect.top };
      // A click without a box zooms nothing; a box zooms once and the tool goes back to the cursor.
      if (Math.abs(end.x - start.x) > CLICK_SLOP && Math.abs(end.y - start.y) > CLICK_SLOP) {
        this.surface.zoomTo(start, end);
        this.store.getState().setPointerTool(null);
      }
      this.render();
      return;
    }
    if (this.creating !== null) {
      // A drag places the second anchor on release; a three-point tool then waits for a click.
      if (this.creating.dragged) {
        this.creating.dragged = false;
        this.creating.placed = Math.max(this.creating.placed, 2);
      }
      const { drawing, placed } = this.creating;
      if (POINT_COUNT[drawing.type] === 1 || placed >= POINT_COUNT[drawing.type]) this.finish();
      return;
    }
    if (this.dragging !== null) {
      this.dragging = null;
      this.surface.setPanZoom(true);
    }
    this.letGo(true);
  };

  /** The system took the pointer (a touch become a gesture): what the grip held goes back. */
  private readonly onPointerCancel = (): void => {
    this.letGo(false);
  };

  private letGo(keep: boolean): void {
    if (this.held === null) return;
    this.held.drop(keep);
    this.held = null;
    this.surface.setPanZoom(true);
  }

  private cancelCreating(): void {
    this.creating = null;
    this.surface.setPanZoom(true);
  }

  private finish(): void {
    const creating = this.creating;
    if (creating === null) return;
    this.creating = null;
    this.surface.setPanZoom(true);
    const s = this.store.getState();
    s.add(creating.drawing);
    s.select(creating.drawing.id);
    if (!s.stayInDrawing) s.setTool(null);
    if (creating.drawing.type === 'text') this.callbacks.openSettings(creating.drawing.id);
    this.callbacks.created?.(creating.drawing);
  }

  private readonly onPointerLeave = (): void => {
    if (this.dragging === null && this.creating === null) this.store.getState().hover(null);
  };

  private readonly onDoubleClick = (event: MouseEvent): void => {
    const p = this.local(event);
    const found = p === null ? null : this.hitAt(p);
    if (found === null) return;
    event.stopPropagation();
    this.callbacks.openSettings(found.drawing.id);
  };

  private readonly onKeyDown = (event: KeyboardEvent): void => {
    this.shift = event.shiftKey;
    if (!isBareKeyOutsideField(event) || this.callbacks.blocked()) return;
    const s = this.store.getState();
    if (event.key === 'Escape') {
      if (this.held !== null) {
        this.held.drop(false);
      } else if (this.creating !== null) {
        this.cancelCreating();
        this.render();
      } else if (s.pointerTool !== null) {
        if (this.zooming !== null) this.surface.setPanZoom(true);
        this.zooming = null;
        s.setPointerTool(null);
        this.render();
      } else if (s.tool !== null) {
        s.setTool(null);
      } else if (s.selectedId !== null) {
        s.select(null);
      } else {
        return;
      }
      event.preventDefault();
    } else if ((event.key === 'Delete' || event.key === 'Backspace') && s.selectedId !== null) {
      event.preventDefault();
      this.erase(s.selectedId);
    }
  };

  /** A right click on a drawing selects it, so the chart's menu offers its items (LP5); off
   *  every drawing it clears the selection, so the menu never names one not clicked. */
  private pickForMenu(event: PointerEvent): void {
    const p = this.local(event);
    const s = this.store.getState();
    if (p === null || s.tool !== null || this.callbacks.blocked()) return;
    s.select(this.hitAt(p)?.drawing.id ?? null);
  }

  /** Remove a drawing, offering Undo. */
  private erase(id: string): void {
    const drawing = this.store.getState().drawings.find((d) => d.id === id);
    if (drawing === undefined) return;
    if (this.callbacks.erase) {
      this.callbacks.erase(id);
      return;
    }
    const removed = this.store.getState().remove(id);
    if (removed !== null) {
      this.callbacks.removed(TOOL_LABELS[removed.drawing.type], () => {
        this.store.getState().restore(removed);
      });
    }
  }

  private readonly onKeyUp = (event: KeyboardEvent): void => {
    this.shift = event.shiftKey;
  };
}
