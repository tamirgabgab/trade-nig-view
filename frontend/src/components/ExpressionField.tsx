import { SquarePen } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import type { Interval } from '../api/bars.ts';
import { checkLine, MAX_EXPRESSION, useExpressionCheck } from '../api/expressions.ts';
import { ExpressionEditor } from './ExpressionEditor.tsx';
import styles from './ExpressionField.module.css';
import { IconButton } from './IconButton.tsx';
import { useDebounced } from './lab/useDebounced.ts';
import type { ExpressionReads } from './ruleTarget.ts';

/**
 * An expression (NT3, ADR 0166) typed in a row or a parameter: the backend checks it as it is
 * typed (the column and the message; nothing here parses it), and a button opens the full editor
 * with completion and the saved expressions.
 */
export function ExpressionField({
  value,
  onChange,
  onCommit,
  interval,
  reads = {},
  label,
  want = 'any',
}: {
  value: string;
  onChange: (text: string) => void;
  /** On leaving the field or applying the editor (an indicator's parameter is set then). */
  onCommit?: (text: string) => void;
  /** The bars it is read on: `hour` is refused on daily ones. */
  interval: Interval;
  /** The bars its drawing is read on, where they are not the chart's (null: none, LK12). */
  reads?: ExpressionReads | null;
  label: string;
  /** A row that is the expression alone wants true or false. */
  want?: 'bool' | 'any';
}) {
  const [editing, setEditing] = useState(false);
  const settled = useDebounced(value, 300);
  const line = checkLine(useExpressionCheck(settled, interval).data, want);
  return (
    <span className={styles.field}>
      <input
        className={styles.input}
        aria-label={label}
        value={value}
        maxLength={MAX_EXPRESSION}
        spellCheck={false}
        autoComplete="off"
        placeholder="e.g. sma(20) > sma(50)"
        onChange={(e) => {
          onChange(e.target.value);
        }}
        onBlur={(e) => onCommit?.(e.target.value)}
      />
      <IconButton
        label={`Edit ${label}`}
        tooltip="Open the full editor"
        icon={<SquarePen size={14} />}
        onClick={() => {
          setEditing(true);
        }}
      />
      {line !== null && value.trim() !== '' && (
        <span className={line.wrong ? styles.wrong : styles.check} aria-live="polite">
          {line.text}
        </span>
      )}
      {editing &&
        createPortal(
          <ExpressionEditor
            text={value}
            interval={interval}
            reads={reads}
            want={want}
            onApply={(text) => {
              setEditing(false);
              onChange(text);
              onCommit?.(text);
            }}
            onClose={() => {
              setEditing(false);
            }}
          />,
          document.body,
        )}
    </span>
  );
}
