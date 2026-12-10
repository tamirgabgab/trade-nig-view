import type { Verdict } from '../api/tradeSize.ts';
import { Badge } from './Badge.tsx';
import { datesIn } from './calendar.ts';
import styles from './ForecastPanel.module.css';

/**
 * A pre-trade check's PASS or BLOCK (DT5, ADR 0126) and every reason with how to fix it: a
 * blocking reason first, then the warnings. The other side of a position held is an exit, only
 * warned.
 */
export function VerdictReasons({ verdict: v }: { verdict: Verdict }) {
  const reasons = [...v.reasons].sort((a, b) => Number(b.block) - Number(a.block));
  return (
    <div aria-label="Pre-trade check">
      <p className={styles.summary}>
        <Badge tone={v.passed ? 'up' : 'down'}>{v.passed ? 'PASS' : 'BLOCK'}</Badge>
        {v.exit && ' An exit: the other side of a position held, so nothing blocks it.'}
      </p>
      {reasons.length > 0 && (
        <ul className={styles.reasons}>
          {reasons.map((r) => (
            <li key={r.code}>
              <strong>{r.block ? 'Blocks' : 'Warning'}:</strong> {datesIn(r.text)}{' '}
              <span className={styles.fix}>Fix: {datesIn(r.fix)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
