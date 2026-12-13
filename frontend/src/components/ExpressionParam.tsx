import { useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { writtenOut } from '../api/expressions.ts';
import { ExpressionField } from './ExpressionField.tsx';
import styles from './IndicatorSettingsPanel.module.css';

/**
 * The Expression indicators' text input (NT3): checked as it is typed, set on leaving the field,
 * a saved one's `$name` written out first (the indicator keeps the full text).
 */
export function ExpressionParam({
  label,
  value,
  interval,
  onCommit,
}: {
  label: string;
  value: string;
  /** The chart's bars: `hour` is refused on daily ones. */
  interval: Interval;
  onCommit: (text: string) => void;
}) {
  const [text, setText] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const commit = (typed: string) => {
    if (typed.trim() === '') return;
    writtenOut(typed, interval).then(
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
