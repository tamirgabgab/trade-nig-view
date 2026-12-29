import type { LedgerPerformance } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';
import styles from './Portfolio.module.css';

const days = (n: number | null) => (n === null ? 'not yet' : format(n, 'count'));

/** How far the portfolio fell from its peaks (DH0, ADR 0290): the last day against its peak and
 *  the five deepest falls of the time-weighted growth, beside the benchmark on the same days. */
export function Falls({
  data,
}: {
  data: Pick<LedgerPerformance, 'falls' | 'below_peak' | 'benchmark'>;
}) {
  const [deepest] = data.falls;
  return (
    <section className={styles.section} aria-label="Deepest falls">
      <h2 className={styles.heading}>Deepest falls</h2>
      {deepest === undefined ? (
        <p className={styles.note}>Never below its peak.</p>
      ) : (
        <>
          <p className={styles.note} aria-label="Below the peak">
            {data.below_peak < 0
              ? `Now ${formatFraction(data.below_peak)} from its peak.`
              : 'Now at its peak.'}{' '}
            The deepest fall was {formatFraction(deepest.depth)}, from {formatDay(deepest.start)} to{' '}
            {formatDay(deepest.trough)}. Of the time-weighted growth: a deposit or a withdrawal is
            not in it.
          </p>
          <table className={planner.table} aria-label="Deepest falls">
            <thead>
              <tr>
                <th scope="col">Peak</th>
                <th scope="col">Lowest</th>
                <th scope="col">Back at the peak</th>
                <th scope="col" className={styles.num}>
                  Depth
                </th>
                {data.benchmark !== null && (
                  <th
                    scope="col"
                    className={styles.num}
                    title="Its return from the same peak's day to the same lowest day"
                  >
                    {data.benchmark}
                  </th>
                )}
                <th scope="col" className={styles.num} title="Calendar days, as the two beside it">
                  Days down
                </th>
                <th scope="col" className={styles.num}>
                  Days back
                </th>
                <th scope="col" className={styles.num} title="To the last day when it is not back">
                  In all
                </th>
              </tr>
            </thead>
            <tbody>
              {data.falls.map((f) => (
                <tr key={f.start}>
                  <th scope="row">{formatDay(f.start)}</th>
                  <td>{formatDay(f.trough)}</td>
                  <td>{f.recovery === null ? 'not yet' : formatDay(f.recovery)}</td>
                  <td className={styles.num}>{formatFraction(f.depth)}</td>
                  {data.benchmark !== null && (
                    <td className={styles.num}>{formatFraction(f.benchmark)}</td>
                  )}
                  <td className={styles.num}>{days(f.days_down)}</td>
                  <td className={styles.num}>{days(f.days_to_recover)}</td>
                  <td className={styles.num}>{days(f.days)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
