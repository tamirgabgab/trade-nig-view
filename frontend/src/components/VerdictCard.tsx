import type { ReactNode } from 'react';

import type { Verdict } from './verdicts.ts';
import styles from './VerdictCard.module.css';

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
        <span className={styles.badge} data-alert={verdict.alert || undefined}>
          {verdict.badge}
        </span>
      </div>
      <p className={styles.key}>
        <span className={styles.value}>{verdict.key}</span>
        <span className={styles.keyNote}>{verdict.keyNote}</span>
      </p>
      <p className={styles.caption}>{verdict.caption}</p>
      {children}
      {verdict.facts.length > 0 && (
        <dl className={styles.facts}>
          {verdict.facts.map(([label, value]) => (
            <div key={label} className={styles.fact}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
