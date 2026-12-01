import type { ReactNode } from 'react';

import { useFoldStore, type FoldId } from '../store/foldStore.ts';
import styles from './VerdictCard.module.css';

/**
 * Everything a panel showed before G2, folded under its verdict card (a native `<details>`): closed
 * at first, then open or closed as the user left it, per panel. The details stay mounted while
 * closed, so their own selects keep their state.
 */
export function Fold({ id, children }: { id: FoldId; children: ReactNode }) {
  const open = useFoldStore((s) => s.open[id]);
  const record = (now: boolean) => {
    if (now !== useFoldStore.getState().open[id]) useFoldStore.getState().setOpen(id, now);
  };
  return (
    <details
      className={styles.fold}
      open={open}
      onToggle={(event) => {
        record(event.currentTarget.open); // e.g. opened by find-in-page
      }}
    >
      <summary
        className={styles.summary}
        onClick={(event) => {
          // Recorded on the click, not on the later toggle event: a panel that swaps to its
          // skeleton right after the click unmounts the details before that event fires.
          event.preventDefault();
          record(!open);
        }}
      >
        Details
      </summary>
      {children}
    </details>
  );
}
