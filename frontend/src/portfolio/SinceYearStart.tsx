import { formatDay } from '../components/calendar.ts';
import { localToday } from '../components/lessonsView.ts';
import planner from '../planner/Planner.module.css';
import styles from './Portfolio.module.css';
import { yearStart } from './stack.ts';

/** What each part of a stack was at the year's start and is now (DH4, DH5). */
export function SinceYearStart({
  label,
  days,
  rows,
  text,
  change,
}: {
  label: string;
  days: readonly string[];
  /** The last may be the sum of the others. */
  rows: readonly { name: string; values: readonly number[]; total?: boolean }[];
  text: (value: number) => string;
  /** The change's heading and its text. */
  change: { name: string; text: (value: number) => string };
}) {
  const start = yearStart(days, localToday());
  return (
    <table className={`${planner.table} ${styles.pairs}`} aria-label={label}>
      <thead>
        <tr>
          <th scope="col">Part</th>
          {[formatDay(days[start] ?? ''), formatDay(days.at(-1) ?? ''), change.name].map((h, i) => (
            <th key={i} scope="col" className={styles.num}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(({ name, values, total }) => {
          const [then, now] = [values[start] ?? 0, values.at(-1) ?? 0];
          return (
            <tr key={name} className={total === true ? styles.total : undefined}>
              <th scope="row">{name}</th>
              <td className={styles.num}>{text(then)}</td>
              <td className={styles.num}>{text(now)}</td>
              <td className={styles.num}>{change.text(now - then)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
