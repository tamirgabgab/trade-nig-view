import type { ReactNode } from 'react';

import styles from './Notice.module.css';

/**
 * A short message about a panel's state (UX3, ADR 0102): what is off and where to turn it on,
 * an offline source, a warning. One line or two, never a wall of setup text: the rest is behind
 * its link. `role` is `status` for a quiet fact, `alert` for an error the user just caused.
 */
export function Notice({
  tone = 'info',
  role,
  children,
}: {
  tone?: 'info' | 'warning' | 'error';
  role?: 'status' | 'alert' | undefined;
  children: ReactNode;
}) {
  return (
    <p className={styles.notice} data-tone={tone} role={role}>
      {children}
    </p>
  );
}
