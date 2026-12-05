import type { NewsBand, NewsStudy } from '../api/news.ts';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';

const in100 = (x: number) => format(x * 100, 'number');

/** "1.97 ± 1.54": the mean in % with its 95 % interval's half width (the interval is symmetric). */
function cell(band: NewsBand, i: number): string {
  const [mean, lo, hi] = [band.mean[i], band.lo[i], band.hi[i]];
  if (mean === null || mean === undefined) return '—';
  return lo === null || lo === undefined || hi === null || hi === undefined
    ? in100(mean)
    : `${in100(mean)} ± ${in100((hi - lo) / 2)}`;
}

/** The event study's days around the unusual news days (E9): size and direction, with intervals. */
export function NewsStudyTable({ study: s }: { study: NewsStudy }) {
  const over = s.benchmark === null ? '' : ` over ${s.benchmark}`;
  return (
    <section className={styles.section} aria-label="Event study">
      <h3 className={styles.heading}>Around {s.events.length} unusual news days</h3>
      <p className={styles.summary}>
        The mean daily log return{over} each day from the news day (0), in %, ± its 95 % interval.
        |Move| is the size, Direction the sign.
      </p>
      <div className={styles.scroll}>
        <table className={styles.table} aria-label="Excess return by day">
          <thead>
            <tr>
              <th scope="col">Day</th>
              <th scope="col">|Move| %</th>
              <th scope="col">Direction %</th>
            </tr>
          </thead>
          <tbody>
            {s.offsets.map((k, i) => (
              <tr key={k}>
                <th scope="row">{k > 0 ? `+${String(k)}` : k === 0 ? '0 (news)' : String(k)}</th>
                <td>{cell(s.absolute, i)}</td>
                <td>{cell(s.signed, i)}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">Other days</th>
              <td>{s.otherAbsolute === null ? '—' : in100(s.otherAbsolute)}</td>
              <td>{s.otherSigned === null ? '—' : in100(s.otherSigned)}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
