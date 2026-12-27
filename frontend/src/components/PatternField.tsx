import { useId, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import styles from './DateField.module.css';
import fieldStyles from './Field.module.css';
import { amountMark } from './formatNumber.ts';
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
  amount = false,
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
  /** It holds amounts: dots while Hide amounts is on, as NumberInput's. */
  amount?: boolean;
  className?: string | undefined;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const errorId = useId();
  // A value changed from outside drops what was typed.
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    setShown(value);
    setDraft(null);
    setProblem(null);
  }
  const input = useRef<HTMLInputElement>(null);
  useHeldSubmit(input);
  const text = draft ?? (value === '' ? '' : format(value));

  /** Takes what is typed, if it reads; false when it is refused. */
  // Emptied, an optional field holds none.
  const read = (typed: string): { value: string } | { problem: string } =>
    typed.trim() === '' && optional ? { value: '' } : parse(typed);
  const commit = (): boolean => {
    if (draft === null) return true;
    const got = read(draft);
    if ('problem' in got) {
      setProblem(got.problem);
      return false;
    }
    setProblem(null);
    setDraft(null);
    if (got.value !== value) onChange(got.value);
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
        data-refused={problem === null ? undefined : ''}
        placeholder={placeholder}
        value={text}
        data-amount={amount ? amountMark(value) : undefined}
        onChange={(event) => {
          const next = mask(event.target.value, text);
          setDraft(next);
          // A refused value's error goes the moment the typed text reads.
          if (problem !== null && 'value' in read(next)) setProblem(null);
        }}
        onBlur={() => {
          commit();
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            if (!flushSync(commit)) event.preventDefault();
          } else if (event.key === 'Escape' && draft !== null) {
            event.stopPropagation(); // undo the typing, not close a dialog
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
