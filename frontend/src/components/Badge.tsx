import type { HTMLAttributes } from 'react';

import styles from './Badge.module.css';

export type BadgeTone = 'neutral' | 'accent' | 'up' | 'down' | 'warning';

/**
 * A short label beside a name or in a cell (UX3, ADR 0102): Synthetic, Halted, Buy, a verdict.
 * One shape everywhere, outlined; the tone says what kind of fact it is (up and down only for a
 * direction of price or money).
 */
export function Badge({
  tone = 'neutral',
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      {...props}
      className={[styles.badge, className].filter(Boolean).join(' ')}
      data-tone={tone}
    />
  );
}
