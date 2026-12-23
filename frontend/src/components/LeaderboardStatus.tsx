import type { LeaderboardRun } from '../api/leaderboard.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { datesIn } from './calendar.ts';
import { symbolName } from './symbolName.ts';

/** A leaderboard run's state: its progress while it runs, how it ended, the symbols left out. */
export function LeaderboardStatus({ run }: { run: LeaderboardRun }) {
  const skipped = Object.entries(run.skipped);
  return (
    <>
      {run.status === 'running' && (
        <p className={f.note} role="status">
          <progress max={run.total || 1} value={run.done} aria-label="Leaderboard progress" />{' '}
          {run.total > 0
            ? `${String(run.done)} of ${String(run.total)} windows walked`
            : 'Loading the bars…'}
        </p>
      )}
      {run.status === 'done' && (
        <p className={f.note}>
          Done: data to {datesIn(run.until)}; the holdout from {datesIn(run.holdout ?? '—')} is seen
          only by the chosen model.
        </p>
      )}
      {run.status === 'stopped' && (
        <p className={f.note}>Stopped: Resume with the same choices continues where it stopped.</p>
      )}
      {run.status === 'failed' && (
        <p className={styles.error} role="alert">
          The run failed: {run.error}
        </p>
      )}
      {skipped.length > 0 && (
        <p className={f.note}>
          Not loaded: {skipped.map(([s, why]) => `${symbolName(s)} (${why})`).join('; ')}
        </p>
      )}
    </>
  );
}
