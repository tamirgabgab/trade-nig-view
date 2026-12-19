import { formatDay } from '../calendar.ts';
import type { PageChartView } from './usePageChart.ts';

const DAY_MS = 86_400_000;
const isoOf = (day: number) => new Date(Math.round(day) * DAY_MS).toISOString().slice(0, 10);

/** A day axis (UTC days) zoomed inside a year, with no year to name: the window's first and last
 *  day at its ends instead (UT6). */
export function EdgeDates({
  view,
  right,
  y,
  className,
}: {
  view: PageChartView;
  /** The plot's right end, in px. */
  right: number;
  y: number;
  className?: string | undefined;
}) {
  return (
    <>
      <text className={className} x={view.plot.left} y={y}>
        {formatDay(isoOf(view.from))}
      </text>
      <text className={className} x={right} y={y} textAnchor="end">
        {formatDay(isoOf(view.to))}
      </text>
    </>
  );
}
