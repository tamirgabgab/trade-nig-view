import { EdgeDates } from '../components/pageChart/EdgeDates.tsx';
import type { PageChartView } from '../components/pageChart/usePageChart.ts';
import { niceTicks } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { DAY_MS, dayOf } from './plannerCharts.ts';

/** The years under a day axis (UTC days), or its first and last day once zoomed inside one. */
export function YearAxis({ view, width, y }: { view: PageChartView; width: number; y: number }) {
  const yearOf = (day: number) => new Date(day * DAY_MS).getUTCFullYear();
  const years = niceTicks(
    yearOf(view.from),
    yearOf(view.to),
    Math.max(2, Math.round(width / 110)),
  ).filter((year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= view.from);
  return (
    <>
      {years.map((year) => (
        <text
          key={year}
          className={styles.axisTick}
          x={view.x(dayOf(`${String(year)}-01-01`))}
          y={y}
          textAnchor="middle"
        >
          {year}
        </text>
      ))}
      {view.zoomed && years.length < 2 && (
        <EdgeDates view={view} right={width - view.plot.right} y={y} className={styles.axisTick} />
      )}
    </>
  );
}
