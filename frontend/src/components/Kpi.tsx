import type { ReactNode } from 'react';

import { direction, inColor } from './formatNumber.ts';
import styles from './Kpi.module.css';
import { useFitLine } from './useFitLine.ts';

/**
 * A key number (UX3, ADR 0103): its name, its value and an optional line under it (buy-and-hold's,
 * a share). It is a group of a `<dl>`: the strips and the cards of key numbers are lists of these.
 * `lead` makes the first number of a strip larger. `tone` is the signed number (a gain or a loss)
 * whose direction colours the value (UX4): up green, down red, zero the text's colour. The value
 * stays on one line, a text size smaller when it does not fit (UT1, `useFitLine`): a change or a
 * count belongs in `sub`.
 */
export function Kpi({
  label,
  value,
  sub,
  lead = false,
  boxed = false,
  tone,
  title,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  lead?: boolean;
  /** In a grid of cards (the Agents' accounts and agents) rather than a strip. */
  boxed?: boolean;
  /** A gain or a loss: its sign colours the value; null or none: no colour. */
  tone?: number | null | undefined;
  title?: string | undefined;
}) {
  const ref = useFitLine<HTMLDivElement>();
  return (
    <div
      ref={ref}
      className={styles.kpi}
      data-lead={lead ? '' : undefined}
      data-boxed={boxed ? '' : undefined}
      data-dir={tone === undefined || tone === null ? undefined : direction(tone)}
      title={title}
    >
      <dt className={styles.label}>{label}</dt>
      <dd className={styles.value} data-line>
        {tone !== undefined && tone !== null && typeof value === 'string' ? inColor(value) : value}
      </dd>
      {sub !== undefined && <dd className={styles.sub}>{sub}</dd>}
    </div>
  );
}
