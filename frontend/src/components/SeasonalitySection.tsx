import { useSeasonality, type SeasonCell } from '../api/seasonality.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { formatDay } from './calendar.ts';
import { format } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import styles from './StatisticsPanel.module.css';

/** Holm-adjusted p under which a cell is marked. */
const ALPHA = 0.05;
const pct = (v: number) => format(v, 'fraction');

function cutTable(title: string, cells: SeasonCell[]) {
  return (
    <table className={styles.season} aria-label={title}>
      <thead>
        <tr>
          <th scope="col">{title}</th>
          <th scope="col">Mean</th>
          <th scope="col">Up</th>
          <th scope="col">N</th>
          <th scope="col">95% interval</th>
          <th scope="col">p (Holm)</th>
        </tr>
      </thead>
      <tbody>
        {cells.map((c) => (
          <tr
            key={c.label}
            className={c.p_holm !== null && c.p_holm < ALPHA ? styles.significant : undefined}
          >
            <th scope="row">{c.label}</th>
            <td>{pct(c.mean)}</td>
            <td>{pct(c.positive)}</td>
            <td>{format(c.n, 'count')}</td>
            <td>
              {c.ci_low === null || c.ci_high === null
                ? '—'
                : `${pct(c.ci_low)} to ${pct(c.ci_high)}`}
            </td>
            <td>{format(c.p_holm, 'stat')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The Statistics tab's Seasonality (SA1): the charted symbol's daily returns by month, weekday
 *  and turn of the month, whatever the chart's interval; follows ADJ and the replay cursor. */
export function SeasonalitySection({ returns }: { returns: 'log' | 'simple' }) {
  const symbol = useChartStore((s) => s.symbol);
  const adjusted = useChartStore((s) => s.adjusted);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const origin = replaying && cursor !== null ? barSeconds(cursor) : null;
  const result = useSeasonality({ symbol, returns, adjusted, origin });
  const data = result.data;
  return (
    <section aria-label="Seasonality">
      <h3 className={styles.heading}>
        Seasonality: {returns === 'log' ? 'log' : 'simple'} return per day
      </h3>
      {result.isError ? (
        <p className={styles.empty} role="alert">
          No seasonality: {result.error.message}
        </p>
      ) : data === undefined ? (
        <p className={styles.empty}>Reading the daily bars…</p>
      ) : (
        <>
          <p className={styles.summary}>
            {formatDay(data.first)} → {formatDay(data.last)}, whole months only. Each cell against
            the rest of its cut; marked where Holm&apos;s p is under {format(ALPHA, 'stat')} over
            all the cells (<LearnLink target="seasonality">how it is tested</LearnLink>).
          </p>
          {cutTable('Month', data.months)}
          {cutTable('Weekday', data.weekdays)}
          {cutTable('Turn of month', data.turn)}
        </>
      )}
    </section>
  );
}
