import { stopPassport, type Passport, type PassportRun } from '../api/leaderboard.ts';
import { Button } from './Button.tsx';
import f from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { PassportTable } from './PassportTable.tsx';
import { passportText } from './passportText.ts';
import styles from './StrategyPanel.module.css';

/** A row's robustness (BT3): its check, or the button that runs it, its progress and Stop. */
export function PassportSection({
  name,
  passport,
  run,
  sharpe,
  disabled,
  onCheck,
}: {
  name: string;
  passport: Passport | null | undefined;
  /** The check asked for last, when it is this row's. */
  run: PassportRun | null;
  /** The account's: with none above zero there is nothing to keep. */
  sharpe: number | null | undefined;
  disabled: boolean;
  onCheck: () => void;
}) {
  const poor =
    (sharpe ?? 0) > 0 ? null : 'Its Sharpe out of sample is not above zero: nothing to check.';
  const running = run?.status === 'running';
  return (
    <section aria-label={`Robustness check of ${name}`}>
      <p className={f.note}>
        <strong>{passportText(passport)}.</strong>{' '}
        {!passport &&
          (poor ??
            'Six tests of its account: doubled costs, a bar late, moved numbers, other starts, without its best part and against shuffled prices.')}
      </p>
      {passport && <PassportTable passport={passport} name={name} />}
      {running && (
        <p className={f.note} role="status">
          <progress max={run.total || 1} value={run.done} aria-label="Robustness check progress" />{' '}
          {run.total > 0
            ? `${format(run.done, 'count')} of ${format(run.total, 'count')} runs`
            : 'Loading the bars…'}
        </p>
      )}
      {run?.status === 'stopped' && <p className={f.note}>The check was stopped.</p>}
      {run?.status === 'failed' && (
        <p className={styles.error} role="alert">
          The check failed: {run.error}
        </p>
      )}
      {running ? (
        <Button size="sm" onClick={() => void stopPassport()}>
          Stop the check
        </Button>
      ) : (
        <Button
          size="sm"
          disabled={disabled || poor !== null}
          title={poor ?? 'Runs its account again with one thing changed at a time'}
          onClick={onCheck}
        >
          {passport ? 'Check robustness again' : 'Check robustness'}
        </Button>
      )}
    </section>
  );
}
