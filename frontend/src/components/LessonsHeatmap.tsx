import type { JournalLessons } from '../api/journal.ts';
import styles from './ForecastPanel.module.css';
import own from './LessonsSection.module.css';
import { format } from './formatNumber.ts';
import { rTint, TOO_FEW, WEEKDAYS } from './lessonsView.ts';

/**
 * The mean R by weekday and hour of the decision, in the exchange's clock (LP4, ADR 0153): the
 * weekdays and the hours that hold a decision; a cell under the minimum says too few, uncoloured.
 */
export function LessonsHeatmap({ hours }: { hours: JournalLessons['hours'] }) {
  if (hours.length === 0) return null;
  const days = [...new Set(hours.map((c) => c.weekday))].sort((a, b) => a - b);
  const first = Math.min(...hours.map((c) => c.hour));
  const last = Math.max(...hours.map((c) => c.hour));
  const span = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const at = new Map(hours.map((c) => [`${String(c.weekday)} ${String(c.hour)}`, c]));
  return (
    <div className={styles.scroll}>
      <table className={`${styles.table} ${own.heatmap}`} aria-label="Mean R by weekday and hour">
        <thead>
          <tr>
            <th scope="col">Day</th>
            {span.map((h) => (
              <th key={h} scope="col">
                {format(h, 'count')}:00
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {days.map((d) => (
            <tr key={d}>
              <th scope="row">{WEEKDAYS[d]}</th>
              {span.map((h) => {
                const c = at.get(`${String(d)} ${String(h)}`);
                if (c === undefined) return <td key={h} />;
                const label = `${String(WEEKDAYS[d])} ${format(h, 'count')}:00, ${format(c.count, 'count')} decisions`;
                return c.mean === null ? (
                  <td key={h} title={label} className={own.few}>
                    {TOO_FEW}
                  </td>
                ) : (
                  <td key={h} title={label} style={{ background: rTint(c.mean) }}>
                    {format(c.mean, 'ratio')}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
