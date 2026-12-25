/**
 * The cursors A and B (WV2, ADR 0260): a vertical line on its bar over every pane, with its letter
 * at the foot of the price pane (A's left of its line, B's right: both show on one bar). On the
 * price pane one is dragged from bar to bar through the drawings' manager (`PaneGrip`).
 */
import type { IPanePrimitive, IPrimitivePaneView, PaneAttachedParameter } from 'lightweight-charts';

import type { Bar } from '../api/bars.ts';
import type { PaneGrip } from '../drawings/manager.ts';
import { CLICK_SLOP, HIT_PX } from '../drawings/shapes.ts';
import type { Point } from '../drawings/types.ts';
import type { CursorName } from '../store/cursorStore.ts';

export interface Cursor {
  name: CursorName;
  /** The bar it stands on. */
  index: number;
  /** The time it was placed on: a drag that is given up goes back to it, wherever its bar is by
   *  then (older bars may have loaded before it). */
  time: Bar['time'];
}

type OnMoved = (name: CursorName, time: Bar['time']) => void;

/** What the cursors need from the chart, read when they are drawn or dragged. */
export interface CursorChart {
  indexToX: (index: number) => number | null;
  /** The bar nearest to `x` px; null without bars. */
  barAt: (x: number) => number | null;
  timeAt: (index: number) => Bar['time'] | undefined;
  colors: () => { line: string; background: string };
  font: () => string;
}

const FLAG = { width: 16, height: 16 };

export class CursorLayer implements PaneGrip {
  readonly pointer = 'ew-resize';
  readonly locks = false;

  private onMoved: OnMoved = () => undefined;
  private cursors: readonly Cursor[] = [];
  /** The cursor under the pointer's button, and where it was taken from. */
  private held: { cursor: Cursor; from: Point; moved: boolean } | null = null;
  private requestUpdate: (() => void) | null = null;

  constructor(private readonly chart: CursorChart) {}

  /** The lines on one more pane; `letters` on the price pane alone. */
  pane(letters: boolean): IPanePrimitive {
    const view: IPrimitivePaneView = {
      zOrder: () => 'top',
      renderer: () => ({
        draw: (target) => {
          target.useMediaCoordinateSpace(({ context, mediaSize: { height } }) => {
            const { line, background } = this.chart.colors();
            for (const { name, index } of this.cursors) {
              const at = this.chart.indexToX(index);
              if (at === null) continue;
              const x = Math.round(at);
              context.fillStyle = line;
              context.fillRect(x, 0, name === this.held?.cursor.name ? 2 : 1, height);
              if (!letters) continue;
              const left = name === 'A' ? x - FLAG.width : x;
              context.fillRect(left, height - FLAG.height, FLAG.width, FLAG.height);
              context.fillStyle = background;
              context.font = `600 11px ${this.chart.font()}`;
              context.textAlign = 'center';
              context.textBaseline = 'middle';
              context.fillText(name, left + FLAG.width / 2, height - FLAG.height / 2 + 1);
            }
          });
        },
      }),
    };
    const views = [view];
    return {
      attached: ({ requestUpdate }: PaneAttachedParameter) => {
        this.requestUpdate = requestUpdate; // the whole chart's, whichever pane it came from
      },
      paneViews: () => views,
    };
  }

  /** Show exactly these cursors, and hear one dragged to another bar (its time). */
  set(cursors: readonly Cursor[], onMoved = this.onMoved): void {
    this.cursors = cursors;
    this.onMoved = onMoved;
    if (!cursors.some((c) => c.name === this.held?.cursor.name)) this.held = null;
    this.requestUpdate?.();
  }

  // ---------------------------------------------------------------- PaneGrip

  grips(p: Point): boolean {
    return this.nearest(p.x) !== null;
  }

  grab(p: Point): boolean {
    const cursor = this.nearest(p.x);
    if (cursor === null) return false;
    this.held = { cursor, from: p, moved: false };
    this.requestUpdate?.();
    return true;
  }

  move(p: Point): void {
    const { held } = this;
    if (held === null) return;
    // Under a click's slop nothing moves: a click on the line leaves it on its bar.
    if (!held.moved && Math.hypot(p.x - held.from.x, p.y - held.from.y) <= CLICK_SLOP) return;
    held.moved = true;
    const { name } = held.cursor;
    const index = this.chart.barAt(p.x);
    const time = index === null ? undefined : this.chart.timeAt(index);
    if (index === null || time === undefined) return;
    if (this.cursors.some((c) => c.name === name && c.index === index)) return;
    // On its new bar at once; what listens says so again when it has it.
    this.set(this.cursors.map((c) => (c.name === name ? { name, index, time } : c)));
    this.onMoved(name, time);
  }

  drop(keep: boolean): void {
    const { held } = this;
    if (held === null) return;
    this.held = null;
    if (!keep && held.moved) this.onMoved(held.cursor.name, held.cursor.time);
    this.requestUpdate?.();
  }

  private nearest(x: number): Cursor | null {
    let best: Cursor | null = null;
    let least = HIT_PX;
    for (const cursor of this.cursors) {
      const at = this.chart.indexToX(cursor.index);
      if (at === null || Math.abs(at - x) > least) continue;
      least = Math.abs(at - x);
      best = cursor;
    }
    return best;
  }
}
