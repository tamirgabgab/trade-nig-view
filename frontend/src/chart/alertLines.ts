/**
 * The active price alerts' lines (QW3, ADR 0251): dashed over the price pane, with a bell at the
 * right edge and the level on the price axis. One is dragged to a new level through the drawings'
 * manager (`PaneGrip`), which gives it the pointer only where no drawing is.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  ISeriesPrimitiveAxisView,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import { ICON_PATHS } from '../drawings/iconPaths.ts';
import type { PaneGrip } from '../drawings/manager.ts';
import { CLICK_SLOP, HIT_PX } from '../drawings/shapes.ts';
import type { Point } from '../drawings/types.ts';

export interface AlertLine {
  id: string;
  level: number;
  /** A trade plan's: drawn, not dragged (its level is the plan's). */
  fixed: boolean;
}

const BELL_PX = 12;
const BELL_GAP = 6;

/** What the lines need from the chart, read at paint time. */
export interface AlertLinesChart {
  priceToY: (price: number) => number | null;
  /** The price pane's height, px. */
  height: () => number;
  priceAt: (y: number) => number | null;
  /** The price at the symbol's tick. */
  round: (price: number) => number;
  text: (price: number) => string;
  colors: () => { line: string; background: string };
}

export class AlertLines implements ISeriesPrimitive, PaneGrip {
  readonly pointer = 'ns-resize';
  readonly locks = true;

  private onMoved: (id: string, level: number) => void = () => undefined;
  private lines: readonly AlertLine[] = [];
  private views: readonly ISeriesPrimitiveAxisView[] = [];
  /** The line under the pointer's button, and its level so far (null: not moved yet). */
  private held: { id: string; from: Point; level: number | null } | null = null;
  private hidden = false;
  private requestUpdate: (() => void) | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context, mediaSize: { width } }) => {
        const { line: color, background } = this.chart.colors();
        for (const line of this.hidden ? [] : this.lines) {
          const y = this.chart.priceToY(this.levelOf(line));
          if (y === null) continue;
          context.save();
          context.strokeStyle = color;
          context.lineWidth = line.id === this.held?.id ? 2 : 1;
          context.setLineDash([6, 4]);
          context.beginPath();
          context.moveTo(0, Math.round(y) + 0.5);
          context.lineTo(width, Math.round(y) + 0.5);
          context.stroke();
          context.setLineDash([]);
          const x = width - BELL_PX - BELL_GAP;
          context.fillStyle = background;
          context.fillRect(x - 3, y - BELL_PX / 2 - 2, BELL_PX + 6, BELL_PX + 4);
          context.translate(x, y - BELL_PX / 2);
          context.scale(BELL_PX / 24, BELL_PX / 24);
          context.lineWidth = 2.5;
          context.lineCap = 'round';
          context.lineJoin = 'round';
          for (const d of ICON_PATHS.bell) context.stroke(new Path2D(d));
          context.restore();
        }
      });
    },
  };

  private readonly paneView: IPrimitivePaneView = {
    zOrder: () => 'normal', // under the drawings, which take the pointer first
    renderer: () => this.renderer,
  };

  constructor(private readonly chart: AlertLinesChart) {}

  attached({ requestUpdate }: SeriesAttachedParameter): void {
    this.requestUpdate = requestUpdate;
  }

  detached(): void {
    this.requestUpdate = null;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return [this.paneView];
  }

  priceAxisViews(): readonly ISeriesPrimitiveAxisView[] {
    return this.views;
  }

  /** Draw exactly these lines, and hear one let go at a new level. One held meanwhile stays with
   *  the pointer, unless it is gone. */
  set(lines: readonly AlertLine[], onMoved = this.onMoved): void {
    this.lines = lines;
    this.onMoved = onMoved;
    if (!lines.some((l) => l.id === this.held?.id)) this.held = null;
    const y = (line: AlertLine) => this.chart.priceToY(this.levelOf(line)) ?? -1;
    this.views = lines.map((line) => ({
      coordinate: () => y(line),
      text: () => this.chart.text(this.levelOf(line)),
      textColor: () => this.chart.colors().background,
      backColor: () => this.chart.colors().line,
      // Off the pane it says nothing: the axis would push overlapping labels back into view.
      visible: () => !this.hidden && y(line) >= 0 && y(line) <= this.chart.height(),
    }));
    this.requestUpdate?.();
  }

  /** Leave the lines out while the chart is made into a picture. */
  hide(hidden: boolean): void {
    this.hidden = hidden;
    this.requestUpdate?.();
  }

  /** The line at `y` px of the price pane, for its menu. */
  at(y: number): string | null {
    return this.nearest(y, this.lines)?.id ?? null;
  }

  // ---------------------------------------------------------------- PaneGrip

  grips(p: Point): boolean {
    return this.draggableAt(p.y) !== null;
  }

  grab(p: Point): boolean {
    const line = this.draggableAt(p.y);
    if (line === null) return false;
    this.held = { id: line.id, from: p, level: null };
    this.requestUpdate?.();
    return true;
  }

  move(p: Point): void {
    const { held } = this;
    if (held === null) return;
    // Under a click's slop nothing moves: a click on the line changes no alert.
    if (held.level === null && Math.hypot(p.x - held.from.x, p.y - held.from.y) <= CLICK_SLOP) {
      return;
    }
    const price = this.chart.priceAt(p.y);
    const level = price === null ? 0 : this.chart.round(price);
    if (level <= 0) return; // a price alert's level is above zero: the last one stays
    held.level = level;
    this.requestUpdate?.();
  }

  drop(keep: boolean): void {
    const { held } = this;
    if (held === null) return;
    this.held = null;
    const line = this.lines.find((l) => l.id === held.id);
    if (keep && line !== undefined && held.level !== null && held.level !== line.level) {
      const { level } = held;
      // At its new level until the alerts say so (or, not saved, say the old one again).
      this.set(this.lines.map((l) => (l.id === line.id ? { ...l, level } : l)));
      this.onMoved(line.id, level);
    } else {
      this.requestUpdate?.();
    }
  }

  private levelOf(line: AlertLine): number {
    return line.id === this.held?.id ? (this.held.level ?? line.level) : line.level;
  }

  private draggableAt(y: number): AlertLine | null {
    return this.nearest(
      y,
      this.lines.filter((l) => !l.fixed),
    );
  }

  private nearest(y: number, lines: readonly AlertLine[]): AlertLine | null {
    let best: AlertLine | null = null;
    let least = HIT_PX;
    for (const line of lines) {
      const at = this.chart.priceToY(line.level);
      if (at === null || Math.abs(at - y) > least) continue;
      least = Math.abs(at - y);
      best = line;
    }
    return best;
  }
}
