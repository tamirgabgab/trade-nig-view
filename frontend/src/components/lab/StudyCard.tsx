import type { Study } from '../../api/lab.ts';
import { format } from '../formatNumber.ts';
import styles from './Lab.module.css';
import { logToPercent } from './labModel.ts';
import { StudyHistogram } from './StudyHistogram.tsx';

/** A log return as a signed percent change. */
const pct = (r: number | null) =>
  format(r === null ? null : logToPercent(r), 'percent', { signed: true });

/**
 * An event study's result: what followed the signal vs what follows any bar, the edge with its
 * 95 % interval and a plain verdict, and the two return distributions.
 */
export function StudyCard({ study }: { study: Study }) {
  const [lo, hi] = study.ci95;
  const decided = lo !== null && hi !== null && (lo > 0 || hi < 0);
  const verdict =
    study.events.n < 10
      ? `Only ${String(study.events.n)} events: too few to say anything.`
      : decided
        ? 'The 95 % interval excludes zero: on this sample the rule did differ from an average bar.'
        : 'The 95 % interval includes zero: no evidence that the rule beats an average bar here.';

  return (
    <div className={styles.study}>
      <table className={styles.stats}>
        <thead>
          <tr>
            <th scope="col">{study.horizon}-bar return</th>
            <th scope="col">Count</th>
            <th scope="col">Mean</th>
            <th scope="col">Median</th>
            <th scope="col">Up</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">After the signal</th>
            <td>{format(study.events.n, 'count')}</td>
            <td>{pct(study.events.mean)}</td>
            <td>{pct(study.events.median)}</td>
            <td>{format(study.events.hitRate, 'fraction')}</td>
          </tr>
          <tr>
            <th scope="row">Any bar</th>
            <td>{format(study.baseline.n, 'count')}</td>
            <td>{pct(study.baseline.mean)}</td>
            <td>{pct(study.baseline.median)}</td>
            <td>{format(study.baseline.hitRate, 'fraction')}</td>
          </tr>
        </tbody>
      </table>
      <p className={styles.edge}>
        Edge {pct(study.edge)} · 95 % interval [{pct(lo)}, {pct(hi)}] · t ={' '}
        {format(study.tStat, 'ratio')}
      </p>
      <p className={styles.verdict} data-decided={decided || undefined}>
        {verdict}
      </p>
      <StudyHistogram study={study} />
      <p className={styles.note}>
        At most one signal counts per look-ahead window; one sample, one rule. Not a backtest and
        not investment advice.
      </p>
    </div>
  );
}
