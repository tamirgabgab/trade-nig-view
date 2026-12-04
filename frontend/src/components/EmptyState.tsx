import type { ReactNode } from 'react';

import { Button } from './Button.tsx';
import styles from './EmptyState.module.css';

/**
 * What a panel shows before it has anything to show (G0, UX3): an icon, one line saying what to
 * do, and the button that does it (the panel's primary action, filled).
 */
export function EmptyState({
  icon,
  children,
  action,
}: {
  icon: ReactNode;
  children: ReactNode;
  action?: { label: string; onClick: () => void } | undefined;
}) {
  return (
    <div className={styles.empty}>
      <span className={styles.icon} aria-hidden="true">
        {icon}
      </span>
      <p className={styles.text}>{children}</p>
      {action !== undefined && (
        <Button variant="primary" size="sm" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </div>
  );
}
