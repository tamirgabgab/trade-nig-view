import type { ReactNode } from 'react';

import styles from './EmptyState.module.css';

/**
 * What a panel shows before it has anything to show (G0): an icon, one line saying what to do,
 * and the button that does it.
 */
export function EmptyState({
  icon,
  children,
  action,
}: {
  icon: ReactNode;
  children: ReactNode;
  action: { label: string; onClick: () => void };
}) {
  return (
    <div className={styles.empty}>
      <span className={styles.icon} aria-hidden="true">
        {icon}
      </span>
      <p className={styles.text}>{children}</p>
      <button type="button" className={styles.action} onClick={action.onClick}>
        {action.label}
      </button>
    </div>
  );
}
