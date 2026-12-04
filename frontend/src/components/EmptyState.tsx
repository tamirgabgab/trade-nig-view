import type { ReactNode, Ref } from 'react';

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
  actionRef,
}: {
  icon: ReactNode;
  children: ReactNode;
  /** `expanded`: the button opens a panel (with `actionRef`, the focus goes back to it). */
  action?: { label: string; onClick: () => void; expanded?: boolean | undefined } | undefined;
  actionRef?: Ref<HTMLButtonElement> | undefined;
}) {
  return (
    <div className={styles.empty}>
      <span className={styles.icon} aria-hidden="true">
        {icon}
      </span>
      <p className={styles.text}>{children}</p>
      {action !== undefined && (
        <Button
          ref={actionRef}
          variant="primary"
          size="sm"
          aria-expanded={action.expanded}
          onClick={action.onClick}
        >
          {action.label}
        </Button>
      )}
    </div>
  );
}
