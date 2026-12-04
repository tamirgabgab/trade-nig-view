import { useId, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import styles from './DateField.module.css';
import fieldStyles from './Field.module.css';
import { useHeldSubmit } from './useHeldSubmit.ts';

/**
 * A value typed in a fixed form (a time as HH:MM, a month as MM/YYYY), styled as DateField (UX2):
 * the same text on every machine, instead of a native time or month input that follows the
 * system's locale ("--:-- --"). What is typed is taken on Enter or when the field is left if
 * `parse` reads it; else the field is marked, says why under it until it is fixed, and holds its
 * form. Escape brings the value back.
 */
export function PatternField({
  label,
  value,
  onChange,
  placeholder,
  parse,
  format = (v) => v,
  mask = (next) => next,
  optional = false,
  className,
}: {
  /** The accessible name. */
  label: string;
  /** The stored value ('' for none). */
  value: string;
  onChange: (value: string) => void;
  /** The form to type, e.g. "HH:MM". */
  placeholder: string;
  /** The stored value from the text, or why it is refused. */
  parse: (text: string) => { value: string } | { problem: string };
  /** The text a stored value shows. */
  format?: (value: string) => string;
  /** The text after a key (a separator added). */
  mask?: (next: string, previous: string) => string;
  /** Can be emptied ('' then means none). */
  optional?: boolean;
  className?: string | undefined;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const errorId = useId();
  const input = useRef<HTMLInputElement>(null);
  const refused = useRef(false);
  useHeldSubmit(input, refused);
  const text = draft ?? (value === '' ? '' : format(value));

  /** Takes what is typed, if it reads; false when it is refused. */
  const commit = (): boolean => {
    if (draft === null) return true;
    const read: { value: string } | { problem: string } =
      draft.trim() === '' && optional ? { value: '' } : parse(draft);
    if ('problem' in read) {
      refused.current = true;
      setProblem(read.problem);
      return false;
    }
    refused.current = false;
    setProblem(null);
    setDraft(null);
    if (read.value !== value) onChange(read.value);
    return true;
  };

  return (
    <span className={styles.field}>
      <input
        ref={input}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        className={[styles.input, className].filter(Boolean).join(' ')}
        aria-label={label}
        aria-invalid={problem !== null || undefined}
        aria-describedby={problem === null ? undefined : errorId}
        placeholder={placeholder}
        value={text}
        onChange={(event) => {
          const next = mask(event.target.value, text);
          setDraft(next);
          // A refused value's error goes the moment the typed text reads.
          if (problem !== null && 'value' in parse(next)) {
            refused.current = false;
            setProblem(null);
          }
        }}
        onBlur={() => {
          commit();
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            if (!flushSync(commit)) event.preventDefault();
          } else if (event.key === 'Escape' && draft !== null) {
            event.stopPropagation(); // undo the typing, not close a dialog
            refused.current = false;
            setDraft(null);
            setProblem(null);
          }
        }}
      />
      {problem !== null && (
        <span id={errorId} className={fieldStyles.error} role="alert">
          {problem}
        </span>
      )}
    </span>
  );
}
