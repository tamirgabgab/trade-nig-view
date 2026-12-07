import { errorText } from '../api/client.ts';
import { useWalkForward, type WalkQuery } from '../api/evaluate.ts';
import { CalcNote } from './CalcNote.tsx';
import styles from './BacktestPanel.module.css';
import { EquityChart } from './EquityChart.tsx';
import { metricLabel, metricText, trialsText } from './evaluationText.ts';
import f from './ForecastPanel.module.css';
import { formatFraction } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { datesIn } from './calendar.ts';

/**
 * A walk-forward (B4): the out-of-sample windows stitched against buy-and-hold from the first of
 * them, then its metrics, its warnings and each window: when it chose, what it chose and how that
 * did out of sample.
 */
export function WalkResults({
  query,
  height,
  zone,
}: {
  query: WalkQuery;
  height: number;
  zone: string;
}) {
  const result = useWalkForward(query);
  const r = result.data;
  if (result.isFetching && r === undefined) {
    return (
      <p className={f.note} role="status">
        Walking forward: every point in every window, seconds to a minute…
      </p>
    );
  }
  if (result.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(result.error)}
      </p>
    );
  }
  if (r === undefined) return null;
  const label = metricLabel(r.metric);
  const before = r.anchored
    ? 'every year before it'
    : `the ${String(query.in_sample_years)} years before it`;
  const what = r.axes.map((a) => a.what).join(', ');

  return (
    <>
      <CalcNote calc={r.calc} />
      <EquityChart
        time={r.time}
        equity={r.equity}
        held={r.buy_and_hold_equity}
        split={null}
        capital={query.settings.capital}
        height={height}
        zone={zone}
      />
      <p className={f.note}>
        {r.windows.length} windows of {query.out_of_sample_years} year
        {query.out_of_sample_years === 1 ? '' : 's'}: each traded the point with the best {label}{' '}
        over {before}, of {r.points} points{what === '' ? '' : ` (${what})`}, never the bars it
        traded. Efficiency {formatFraction(r.efficiency)} (out-of-sample annual return over the
        chosen points&apos; in-sample one). {trialsText(r.trials, r.deflated_sharpe, r.symbol)}{' '}
        Saved as the idea “{r.idea.idea.name}”.
      </p>
      {r.idea.idea.warnings.length > 0 && (
        <ul className={`${f.note} ${styles.error}`} aria-label="Walk-forward warnings">
          {r.idea.idea.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
      <div className={styles.columns}>
        <MetricsTable
          label="Walk-forward, out of sample"
          strategy={r.strategy}
          held={r.buy_and_hold}
        />
        <table className={`${f.table} ${styles.wide}`} aria-label="Windows">
          <thead>
            <tr>
              <th scope="col">In sample from</th>
              <th scope="col">Out of sample</th>
              <th scope="col">Chosen</th>
              <th scope="col">{label} in sample</th>
              <th scope="col">Return out</th>
              <th scope="col">Buy &amp; hold</th>
              <th scope="col">Trades</th>
            </tr>
          </thead>
          <tbody>
            {r.windows.map((w) => (
              <tr key={w.first}>
                <td>{datesIn(w.in_sample_first)}</td>
                <th scope="row">
                  {datesIn(w.first)} to {datesIn(w.last)}
                </th>
                <td>{w.values.join(', ') || '—'}</td>
                <td>{metricText(r.metric, w.in_sample[r.metric])}</td>
                <td>
                  {w.out_of_sample === null
                    ? 'ruined before'
                    : formatFraction(w.out_of_sample.total_return)}
                </td>
                <td>{formatFraction(w.buy_and_hold.total_return)}</td>
                <td>{w.out_of_sample?.trades ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
