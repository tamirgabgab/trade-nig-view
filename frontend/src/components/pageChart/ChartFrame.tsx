import { ImageDown, ZoomOut } from 'lucide-react';
import { useId, useRef, type ReactNode, type Ref } from 'react';

import { useUiStore } from '../../store/uiStore.ts';
import { IconButton } from '../IconButton.tsx';
import { downloadChartPng } from './chartPng.ts';
import styles from './ChartFrame.module.css';
import type { PageChartView, Plot } from './usePageChart.ts';

/**
 * A page chart's frame (UT6, ADR 0193): the readout on a fixed line above the plot (the pointer's
 * values, never a tooltip over the lines), Reset zoom while zoomed and Download PNG beside it, then
 * the SVG with the axes unclipped and the marks clipped to the plot (a zoomed line never crosses
 * the axis), the crosshair at `cursor` under them and a zoom being dragged over them.
 */
export function ChartFrame({
  title,
  label,
  width,
  height,
  plot,
  view,
  cursor = null,
  readout,
  controls,
  axes,
  footer,
  figure,
  className,
  png = true,
  children,
}: {
  /** The chart's name: the PNG's title and file, and the buttons' names. */
  title: string;
  /** The SVG's accessible name, what it shows in words. */
  label: string;
  width: number;
  height: number;
  plot: Plot;
  /** The zoom and the pointer; null: a chart without them (Frontier, Rotation). */
  view: PageChartView | null;
  /** The crosshair's x in px; null: none. */
  cursor?: number | null;
  readout?: ReactNode;
  /** A row of its own under the readout's line, with the buttons at its end (Equity's scale). */
  controls?: ReactNode;
  /** Drawn unclipped, under the marks: the grid, the ticks, names at the lines' ends. */
  axes?: ReactNode;
  /** Under the SVG: a legend, a note. */
  footer?: ReactNode;
  figure: Ref<HTMLElement>;
  className?: string | undefined;
  /** False: no Download PNG (a printed report). */
  png?: boolean;
  /** The marks, clipped to the plot (none: a chart whose names reach out of it, Rotation). */
  children?: ReactNode;
}) {
  const svg = useRef<SVGSVGElement | null>(null);
  const clip = `plot${useId().replace(/[^A-Za-z0-9_-]/g, '')}`;
  const showError = useUiStore((s) => s.showError);
  const bottom = height - plot.bottom;
  const drag = view?.drag ?? null;
  const bar = Boolean(controls);
  const tools = (
    <span className={styles.tools}>
      {view?.zoomed === true && (
        <IconButton
          label={`Reset zoom: ${title}`}
          tooltip="Reset zoom"
          tooltipSide="bottom-end"
          icon={<ZoomOut size={16} />}
          onClick={view.reset}
        />
      )}
      {png && (
        <IconButton
          label={`Download PNG: ${title}`}
          tooltip="Download PNG"
          tooltipSide="bottom-end"
          icon={<ImageDown size={16} />}
          onClick={() => {
            if (svg.current === null) return;
            downloadChartPng(svg.current, title).catch(() => {
              showError('Could not save the chart as a PNG');
            });
          }}
        />
      )}
    </span>
  );
  return (
    <figure ref={figure} className={[styles.figure, className].join(' ')}>
      <figcaption className={styles.head}>
        <span className={styles.readout}>{readout}</span>
        {!bar && tools}
      </figcaption>
      {bar && (
        // A chart with its own controls keeps the readout's whole line (UT1) and puts its buttons
        // at the end of the controls' row.
        <div className={styles.bar}>
          {controls}
          {tools}
        </div>
      )}
      <svg
        {...view?.svg}
        ref={(element) => {
          svg.current = element;
          view?.svg.ref(element);
        }}
        className={view === null ? undefined : styles.zoomable}
        width={width}
        height={height}
        viewBox={`0 0 ${String(width)} ${String(height)}`}
        role="img"
        aria-label={label}
      >
        <defs>
          <clipPath id={clip}>
            <rect
              x={plot.left}
              y={plot.top}
              width={Math.max(width - plot.left - plot.right, 0)}
              height={Math.max(bottom - plot.top, 0)}
            />
          </clipPath>
        </defs>
        {axes}
        {cursor !== null && (
          <line
            className={styles.cursor}
            data-png="skip"
            x1={cursor}
            x2={cursor}
            y1={plot.top}
            y2={bottom}
          />
        )}
        <g clipPath={`url(#${clip})`}>{children}</g>
        {drag !== null && (
          <rect
            className={styles.drag}
            data-png="skip"
            x={Math.min(...drag)}
            width={Math.abs(drag[1] - drag[0])}
            y={plot.top}
            height={Math.max(bottom - plot.top, 0)}
          />
        )}
      </svg>
      {footer}
    </figure>
  );
}
