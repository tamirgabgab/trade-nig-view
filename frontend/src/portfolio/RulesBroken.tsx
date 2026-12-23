import type { LedgerBroken } from '../api/ledger.ts';
import styles from './Portfolio.module.css';
import { brokeText } from './rulesView.ts';

/** The user's own rules a trade not made yet breaks: marked, never stopped (RM9, ADR 0241). */
export function RulesBroken({ broken }: { broken: readonly LedgerBroken[] }) {
  if (broken.length === 0) return null;
  return (
    <div role="status" aria-label="Your rules it breaks">
      <p className={styles.warning}>
        This breaks {broken.length === 1 ? 'a rule' : 'rules'} of yours:
      </p>
      <ul className={styles.list}>
        {broken.map((b) => (
          <li key={b.rule}>{brokeText(b)}</li>
        ))}
      </ul>
    </div>
  );
}
