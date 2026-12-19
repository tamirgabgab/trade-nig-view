import { useEffect, useRef, useState } from 'react';
import type { KeyboardEvent, PointerEvent } from 'react';

import type { Bar } from '../api/bars.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import type { LogicalRange } from '../chart/seriesData.ts';
import styles from './ChartNavigator.module.css';
import { formatBarTime } from './formatClock.ts';
import { centreOn, indexAt, moveWindow, outline, resizeWindow, share } from './navigatorMath.ts';

type Engine = Pick<
  ChartEngine,
  'onVisibleRangeChange' | 'visibleLogicalRange' | 'setVisibleRange' | 'scrollToLatest'
>;

interface Drag {
  mode: 'move' | 'from' | 'to';
  start: LogicalRange;
  /** The bar under the pointer when the drag began. */
  at: number;
  /** The first bar's time then: older bars loaded mid-drag shift every index. */
  first: Bar['time'] | undefined;
  /** The window the drag set last. */
  last: LogicalRange;
}

const clamp01 = (v: number) => Math.min(Math.max(v, 0), 1);

/**
 * The strip under the main chart (UT8): the loaded bars as a line of closes and the visible
 * window as a box. Drag the box to move, its edges to zoom, click beside it to jump; it follows
 * the chart's own zoom and scroll. A drag to the left edge loads older bars through the chart's
 * own loading, and a replay's bars end at its cursor, so the strip never shows what follows it.
 */
export function ChartNavigator({
  engine,
  bars,
  timeZone,
}: {
  engine: Engine | null;
  bars: readonly Bar[];
  timeZone: string;
}) {
  const [range, setRange] = useState(() => engine?.visibleLogicalRange() ?? null);
  const [shown, setShown] = useState(engine);
  if (shown !== engine) {
    setShown(engine);
    setRange(engine?.visibleLogicalRange() ?? null);
  }
  const [dragging, setDragging] = useState(false);
  const drag = useRef<Drag | null>(null);
  useEffect(() => engine?.onVisibleRangeChange(setRange), [engine]);

  const count = bars.length;
  if (engine === null || range === null || count < 2) return null;
  const left = clamp01(share(range.from, count));
  const right = clamp01(share(range.to, count));
  const barAt = (i: number) => bars[Math.min(Math.max(Math.round(i), 0), count - 1)];
  const dateAt = (i: number) => {
    const bar = barAt(i);
    return bar === undefined ? '' : formatBarTime(bar.time, timeZone);
  };
  const [first, last] = [dateAt(range.from), dateAt(range.to)];
  // The dates beside the box on the side with room, or inside a box wider than half the strip.
  const side = right - left > 0.5 ? 'inside' : left + right > 1 ? 'before' : 'after';

  const indexOf = (event: PointerEvent<HTMLElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    return indexAt(clamp01((event.clientX - box.left) / (box.width || 1)), count);
  };
  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return;
    const at = indexOf(event);
    const edge = (event.target as HTMLElement).dataset['edge'];
    let start = range;
    if (edge === 'from' || edge === 'to') {
      drag.current = { mode: edge, start, at, first: bars[0]?.time, last: start };
    } else {
      if (at < range.from || at > range.to) {
        start = centreOn(range, at, count);
        engine.setVisibleRange(start);
      }
      drag.current = { mode: 'move', start, at, first: bars[0]?.time, last: start };
    }
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(true);
  };
  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d === null) return;
    const at = indexOf(event);
    const first = bars[0]?.time;
    if (first !== d.first) {
      // Older bars loaded under the drag: carry on from the last window, shifted by them (not
      // from the engine's range, which may not have moved yet), and the pointer as it is now.
      const shift = Math.max(
        0,
        bars.findIndex((b) => b.time === d.first),
      );
      const start = { from: d.last.from + shift, to: d.last.to + shift };
      drag.current = { ...d, start, at, first, last: start };
      return;
    }
    const next =
      d.mode === 'move'
        ? moveWindow(d.start, at - d.at, count)
        : resizeWindow(d.start, d.mode, at, count);
    d.last = next;
    engine.setVisibleRange(next);
  };
  const end = () => {
    drag.current = null;
    setDragging(false);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // A held modifier is another shortcut's (Shift+→ steps a replay): the plain keys only.
    if (event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return;
    const step = Math.max(1, (range.to - range.from) / 4);
    const moves: Record<string, () => void> = {
      ArrowLeft: () => {
        engine.setVisibleRange(moveWindow(range, -step, count));
      },
      ArrowRight: () => {
        engine.setVisibleRange(moveWindow(range, step, count));
      },
      Home: () => {
        engine.setVisibleRange(moveWindow(range, -range.from, count));
      },
      End: () => {
        engine.scrollToLatest();
      },
    };
    const move = moves[event.key];
    if (move === undefined) return;
    event.preventDefault();
    move();
  };

  return (
    <div
      className={`${styles.strip} ${dragging ? styles.dragging : ''}`}
      data-testid="chart-navigator"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={end}
      onPointerCancel={end}
    >
      <svg className={styles.line} viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden>
        <polyline points={outline(bars.map((b) => b.close))} />
      </svg>
      <div
        className={styles.box}
        style={{ left: `${left * 100}%`, width: `${(right - left) * 100}%` }}
        role="slider"
        tabIndex={0}
        aria-label="Visible bars"
        aria-valuemin={0}
        aria-valuemax={count - 1}
        aria-valuenow={Math.round(Math.min(Math.max(range.from, 0), count - 1))}
        aria-valuetext={`${first} to ${last}`}
        onKeyDown={onKeyDown}
      >
        <span className={styles.handle} data-edge="from" />
        <span className={styles.handle} data-edge="to" />
        <span className={`${styles.dates} ${styles[side]}`}>{`${first} – ${last}`}</span>
      </div>
    </div>
  );
}
