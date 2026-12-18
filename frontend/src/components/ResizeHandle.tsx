import { useRef, type KeyboardEvent, type PointerEvent } from 'react';

import { PANEL_WIDTHS, usePanelWidthStore, type Panel } from '../store/panelWidthStore.ts';
import styles from './ResizeHandle.module.css';

const STEP = 24;
/** Room the chart keeps when a panel is widened (or, under it, raised). */
const CHART_ROOM = 360;
const CHART_HEIGHT_ROOM = 200;

/**
 * The left edge of a right-hand panel (or the top edge of a panel under the chart): drag it to
 * widen the panel or narrow it; ←/→ (↑/↓ for the top edge) move it by 24 px, a double click
 * restores the default size. Remembered between visits.
 */
export function ResizeHandle({
  panel,
  label,
  edge = 'left',
  shown,
  set,
}: {
  panel: Exclude<Panel, 'columns' | 'rows'>;
  label: string;
  edge?: 'left' | 'top';
  /** The width on screen when the layout caps the stored one (the side panel, UX11). */
  shown?: number;
  /** Where the size goes instead of `panel`'s (the side panel's open tab, UT3); null: its
   *  default. */
  set?: ((width: number | null) => void) | undefined;
}) {
  const stored = usePanelWidthStore((s) => s[panel]);
  const width = shown ?? stored;
  const setWidth = usePanelWidthStore((s) => s.setWidth);
  const drag = useRef<{ at: number; width: number } | null>(null);
  const { min, max, initial } = PANEL_WIDTHS[panel];
  const top = edge === 'top';
  const room = top ? window.innerHeight - CHART_HEIGHT_ROOM : window.innerWidth - CHART_ROOM;
  const apply = (next: number) => {
    const width = Math.min(next, Math.max(room, min));
    if (set === undefined) setWidth(panel, width);
    else set(width);
  };
  const at = (event: PointerEvent<HTMLDivElement>) => (top ? event.clientY : event.clientX);
  // A top edge moves from its panel's height on screen, which the layout may cap.
  const onScreen = (handle: HTMLElement) =>
    (top ? handle.parentElement?.offsetHeight : 0) || width;

  return (
    <div
      role="separator"
      aria-orientation={top ? 'horizontal' : 'vertical'}
      aria-label={label}
      aria-valuenow={width}
      aria-valuemin={min}
      aria-valuemax={max}
      tabIndex={0}
      className={top ? styles.top : styles.handle}
      onPointerDown={(event: PointerEvent<HTMLDivElement>) => {
        if (event.button !== 0) return;
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        drag.current = { at: at(event), width: onScreen(event.currentTarget) };
      }}
      onPointerMove={(event: PointerEvent<HTMLDivElement>) => {
        if (drag.current !== null) apply(drag.current.width + drag.current.at - at(event));
      }}
      onPointerUp={() => {
        drag.current = null;
      }}
      onPointerCancel={() => {
        drag.current = null;
      }}
      onDoubleClick={() => {
        if (set === undefined) setWidth(panel, initial);
        else set(null);
      }}
      onKeyDown={(event: KeyboardEvent<HTMLDivElement>) => {
        const keys = top
          ? { ArrowUp: STEP, ArrowDown: -STEP }
          : { ArrowLeft: STEP, ArrowRight: -STEP };
        const delta = (keys as Record<string, number | undefined>)[event.key];
        if (delta === undefined) return;
        event.preventDefault();
        apply(onScreen(event.currentTarget) + delta);
      }}
    />
  );
}
