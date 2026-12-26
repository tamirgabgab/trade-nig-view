import { useState, type ReactNode } from 'react';

import { format } from '../components/formatNumber.ts';
import styles from './Demo.module.css';

/** A phase's steps, folded at first: they are drawn once it is opened. */
export function Phase({
  name,
  done,
  total,
  children,
}: {
  name: string;
  done: number;
  total: number;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details
      open={open}
      onToggle={(event) => {
        setOpen(event.currentTarget.open);
      }}
    >
      <summary className={styles.phase}>
        {name}{' '}
        <span className={styles.count}>
          {format(done, 'count')} of {format(total, 'count')} marked
        </span>
      </summary>
      {open && <ul className={styles.steps}>{children}</ul>}
    </details>
  );
}
