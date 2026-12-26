import type { ReactNode } from 'react';

import { format } from '../components/formatNumber.ts';
import styles from './Day.module.css';

/** A part closed at first, with its count; with nothing in it, what `empty` says or no part. */
export function Folded({
  title,
  count,
  empty,
  children,
}: {
  title: string;
  count: number;
  empty?: string;
  children: ReactNode;
}) {
  if (count === 0) return empty === undefined ? null : <p className={styles.note}>{empty}</p>;
  return (
    <details className={styles.fold}>
      <summary>
        {title} · {format(count, 'count')}
      </summary>
      {children}
    </details>
  );
}
