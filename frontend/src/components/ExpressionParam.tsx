import { useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { writtenOut } from '../api/expressions.ts';
import { ExpressionField } from './ExpressionField.tsx';
import styles from './IndicatorSettingsPanel.module.css';
import type { ExpressionReads } from './ruleTarget.ts';

/**
 * The Expression indicators' text input (NT3): checked as it is typed, set on leaving the field
 * only when the check passes, a saved one's `$name` written out first (the indicator keeps the
 * full text). The chart's settings, Try it and my defaults all edit it here.
 */
export function ExpressionParam({
  label,
  value,
  interval,
  reads = {},
  onCommit,
  want = 'any',
  optional = false,
}: {
  label: string;
  value: string;
  /** The chart's bars: `hour` is refused on daily ones. */
  interval: Interval;
  /** The bars its drawing is read on, where they are not the chart's (null: none, LK12). */
  reads?: ExpressionReads | null;
  onCommit: (text: string) => void;
  want?: 'bool' | 'any';
  /** An emptied field is set too. */
  optional?: boolean;
}) {
  const [text, setText] = useState(value);
  const [shown, setShown] = useState(value);
  const [error, setError] = useState<string | null>(null);
  if (value !== shown) {
    // set elsewhere (a reset, a my default): show it, not the old text
    setShown(value);
    setText(value);
    setError(null);
  }
  const commit = (typed: string) => {
    if (typed.trim() === '') {
      if (optional && value !== '') onCommit('');
      return;
    }
    writtenOut(typed, interval, true).then(
      (full) => {
        setText(full);
        setError(null);
        if (full !== value) onCommit(full);
      },
      (e: unknown) => {
        setError(e instanceof Error ? e.message : String(e));
      },
    );
  };
  return (
    <div className={styles.field}>
      <ExpressionField
        value={text}
        label={label}
        interval={interval}
        reads={reads}
        want={want}
        onChange={(t) => {
          setText(t);
          setError(null);
        }}
        onCommit={commit}
      />
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
