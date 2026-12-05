import { useId, type ReactNode, type Ref } from 'react';

import { Button } from './Button.tsx';
import styles from './EmptyState.module.css';

/** An empty panel's action: its name, what it does, and why it cannot be done yet (UX6). */
export interface EmptyAction {
  label: string;
  onClick: () => void;
  /** The button opens a panel (with `actionRef`, the focus goes back to it). */
  expanded?: boolean | undefined;
  /** Set: the button is disabled, and this line says why (beside it, and as its tooltip). */
  blocked?: string | null | undefined;
}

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
  action?: EmptyAction | undefined;
  actionRef?: Ref<HTMLButtonElement> | undefined;
}) {
  const why = useId();
  const blocked = action?.blocked ?? null;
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
          disabled={blocked !== null}
          title={blocked ?? undefined}
          aria-describedby={blocked === null ? undefined : why}
          onClick={action.onClick}
        >
          {action.label}
        </Button>
      )}
      {blocked !== null && (
        <p id={why} className={styles.text}>
          {blocked}
        </p>
      )}
    </div>
  );
}
