import type { ReactNode } from 'react';

import styles from './Notice.module.css';

/**
 * A short message about a panel's state (UX3, ADR 0102): what is off and where to turn it on.
 * One line or two, never a wall of setup text: the rest is behind its link.
 */
export function Notice({ children }: { children: ReactNode }) {
  return <p className={styles.notice}>{children}</p>;
}
