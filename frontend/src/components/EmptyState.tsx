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
  action?: { label: string; icon?: ReactNode; onClick: () => void } | undefined;
}) {
  return (
    <div className={styles.empty}>
      <span className={styles.icon} aria-hidden="true">
        {icon}
      </span>
      <p className={styles.text}>{children}</p>
      {action && (
        <button type="button" className={styles.action} onClick={action.onClick}>
          {action.icon}
          {action.label}
        </button>
      )}
    </div>
  );
}
