import type { ReactNode } from 'react';

import styles from './Kpi.module.css';

/**
 * A key number (UX3, ADR 0102): its name, its value and an optional line under it (buy-and-hold's,
 * a share). It is a group of a `<dl>`: the strips and the cards of key numbers are lists of these.
 * `lead` makes the first number of a strip larger. The colour of a gain or a loss is UX4's.
 */
export function Kpi({
  label,
  value,
  sub,
  lead = false,
  boxed = false,
  title,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  lead?: boolean;
  /** In a grid of cards (the Agents' accounts and agents) rather than a strip. */
  boxed?: boolean;
  title?: string | undefined;
}) {
  return (
    <div
      className={styles.kpi}
      data-lead={lead ? '' : undefined}
      data-boxed={boxed ? '' : undefined}
      title={title}
    >
      <dt className={styles.label}>{label}</dt>
      <dd className={styles.value}>{value}</dd>
      {sub !== undefined && <dd className={styles.sub}>{sub}</dd>}
    </div>
  );
}
