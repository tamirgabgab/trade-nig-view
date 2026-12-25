import type { LeaderboardRun } from '../api/leaderboard.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { datesIn } from './calendar.ts';
import { symbolName } from './symbolName.ts';

type Run = Pick<LeaderboardRun, 'status' | 'done' | 'total' | 'until' | 'error' | 'skipped'> & {
  holdout?: string | null;
};

/** A leaderboard run's state: its progress while it runs, how it ended, the symbols left out.
 *  `resumes`: a stopped one goes on; the portfolio's (BT2) runs again from its start. */
export function LeaderboardStatus({ run, resumes = true }: { run: Run; resumes?: boolean }) {
  const skipped = Object.entries(run.skipped);
  return (
    <>
      {run.status === 'running' && (
        <p className={f.note} role="status">
          <progress max={run.total || 1} value={run.done} aria-label="Leaderboard progress" />{' '}
          {run.total > 0
            ? `${String(run.done)} of ${String(run.total)} ${resumes ? 'windows walked' : 'steps done'}`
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
        <p className={f.note}>
          {resumes
            ? 'Stopped: Resume with the same choices continues where it stopped.'
            : 'Stopped: Run starts it again.'}
        </p>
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
