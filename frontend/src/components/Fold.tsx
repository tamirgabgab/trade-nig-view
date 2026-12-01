import type { ReactNode } from 'react';

import { useFoldStore, type FoldId } from '../store/foldStore.ts';
import styles from './VerdictCard.module.css';

/**
 * Everything a panel showed before G2, folded under its verdict card (a native `<details>`): closed
 * at first, then open or closed as the user left it, per panel.
 */
export function Fold({ id, children }: { id: FoldId; children: ReactNode }) {
  const open = useFoldStore((s) => s.open[id]);
  return (
    <details
      className={styles.fold}
      open={open}
      onToggle={(event) => {
        const now = event.currentTarget.open;
        if (now !== open) useFoldStore.getState().setOpen(id, now);
      }}
    >
      <summary className={styles.summary}>Details</summary>
      {open && children}
    </details>
  );
}
