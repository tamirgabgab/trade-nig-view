import type { ComponentProps } from 'react';

import { EmptyState } from './EmptyState.tsx';
import styles from './PageEmpty.module.css';

const ROWS = [1, 0.7, 0.45, 0.25];

/** A page's empty state (ER4, G0's 5A): centred in the free area, under a still sketch of the rows
 *  the page will show. Not a loader: no pulse and no status, so it never reads as "loading". */
export function PageEmpty(props: ComponentProps<typeof EmptyState>) {
  return (
    <div className={styles.page}>
      <div className={styles.sketch} aria-hidden="true">
        {ROWS.map((opacity) => (
          <span key={opacity} className={styles.row} style={{ opacity }}>
            <span />
            <span />
            <span />
          </span>
        ))}
      </div>
      <EmptyState {...props} />
    </div>
  );
}
