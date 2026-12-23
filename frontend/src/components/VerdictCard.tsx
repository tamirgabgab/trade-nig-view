import type { ReactNode } from 'react';

import type { Verdict } from './verdicts.ts';
import styles from './VerdictCard.module.css';
import { Badge } from './Badge.tsx';
import { Term } from './Term.tsx';

/**
 * The headline an analysis panel opens on (G2): a status badge naming the verdict, the one key
 * number, a line with its interval or test, and a few secondary numbers.
 */
export function VerdictCard({
  title,
  verdict,
  children,
}: {
  title: string;
  verdict: Verdict;
  /** Under the key number (the volatility's rank gauge). */
  children?: ReactNode;
}) {
  return (
    <section className={styles.card} aria-label="Headline">
      <div className={styles.head}>
        <h3 className={styles.title}>{title}</h3>
        <Badge tone={verdict.alert ? 'down' : 'neutral'}>{verdict.badge}</Badge>
      </div>
      <p className={styles.key}>
        <span className={styles.value} data-digits={verdict.keyStat === true || undefined}>
          {verdict.key}
        </span>
        <span className={styles.keyNote}>{verdict.keyNote}</span>
      </p>
      <p className={styles.caption}>{verdict.caption}</p>
      {children}
      {verdict.facts.length > 0 && (
        <dl className={styles.facts}>
          {verdict.facts.map(([label, value, stat]) => (
            <div key={label} className={styles.fact}>
              <dt>
                <Term>{label}</Term>
              </dt>
              <dd data-digits={stat === true || undefined}>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
