import { errorText } from '../api/client.ts';
import { usePaperLessons } from '../api/journal.ts';
import styles from './ForecastPanel.module.css';
import own from './LessonsSection.module.css';
import { format } from './formatNumber.ts';
import { LessonsTable } from './LessonsTable.tsx';

/**
 * The paper trades by strategy (LP4, ADR 0153), apart from the decisions: each account's closed
 * entries and exits, a strategy being its setup (LP3), ranked by their returns with their own
 * family test. The paper accounts trade by themselves: nothing here is a decision of the user.
 */
export function PaperLessonsTable() {
  const paper = usePaperLessons();
  return (
    <>
      <h4 className={own.part}>Paper trades by strategy</h4>
      {paper.isError ? (
        <p className={styles.note} role="alert">
          No paper trades: {errorText(paper.error)}
        </p>
      ) : paper.data === undefined ? (
        <p className={styles.note}>Reading the accounts…</p>
      ) : paper.data.trades === 0 ? (
        <p className={styles.note}>No paper account has closed a trade yet.</p>
      ) : (
        <>
          <p className={styles.note}>
            {format(paper.data.trades, 'count')} closed trades of the paper accounts; a hit is an
            exit on the right side of its entry. A trade two accounts made alike counts once.
          </p>
          <LessonsTable
            label="Paper trades by strategy"
            head="Strategy"
            kind="fraction"
            rows={paper.data.strategies.map((s) => ({ key: s.strategy, name: s.strategy, c: s }))}
          />
        </>
      )}
    </>
  );
}
