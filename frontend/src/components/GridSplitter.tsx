import { useRef, type KeyboardEvent, type PointerEvent } from 'react';

import { PANEL_WIDTHS, useGridSplit, usePanelWidthStore } from '../store/panelWidthStore.ts';
import styles from './GridSplitter.module.css';

/** ←/→ (↑/↓) move the line by 2.5% of the grid. */
const STEP = 25;

/**
 * The line between the grid's charts (UX11): drag it to give one column (`columns`) or row
 * (`rows`) more room, 25% to 75% of the grid; the arrow keys move it, a double click puts it
 * back at Settings › Chart's split (half the grid by default). Remembered between visits (in ‰ of the grid).
 */
export function GridSplitter({ split }: { split: 'columns' | 'rows' }) {
  const value = useGridSplit(split);
  const setWidth = usePanelWidthStore((s) => s.setWidth);
  const dragging = useRef(false);
  const { min, max } = PANEL_WIDTHS[split];
  const across = split === 'columns';

  const follow = (event: PointerEvent<HTMLDivElement>) => {
    const grid = event.currentTarget.parentElement?.getBoundingClientRect();
    if (grid === undefined || grid.width === 0 || grid.height === 0) return;
    const at = across
      ? (event.clientX - grid.left) / grid.width
      : (event.clientY - grid.top) / grid.height;
    setWidth(split, at * 1000);
  };

  return (
    <div
      role="separator"
      // A vertical line between columns, a horizontal one between rows.
      aria-orientation={across ? 'vertical' : 'horizontal'}
      aria-label={across ? 'Resize the chart columns' : 'Resize the chart rows'}
      aria-valuenow={Math.round(value / 10)}
      aria-valuemin={min / 10}
      aria-valuemax={max / 10}
      tabIndex={0}
      className={across ? styles.columns : styles.rows}
      onPointerDown={(event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        dragging.current = true;
      }}
      onPointerMove={(event) => {
        if (dragging.current) follow(event);
      }}
      onPointerUp={() => {
        dragging.current = false;
      }}
      onPointerCancel={() => {
        dragging.current = false;
      }}
      onDoubleClick={() => {
        // Back to Settings › Chart's split (DEF4), which a line not dragged follows.
        setWidth(split, null);
      }}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        const keys: Record<string, number> = across
          ? { ArrowLeft: -STEP, ArrowRight: STEP }
          : { ArrowUp: -STEP, ArrowDown: STEP };
        const delta = keys[event.key];
        if (delta === undefined) return;
        event.preventDefault();
        setWidth(split, value + delta);
      }}
    />
  );
}
