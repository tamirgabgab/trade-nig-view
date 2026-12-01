import { useId, useMemo, useState } from 'react';

import { formatDay } from './calendar.ts';
import styles from './DateField.module.css';
import { DatePicker } from './DatePicker.tsx';
import { daysBetween, maskDay, parseDay } from './dateText.ts';

/** The calendar's range when a field gives none (the Planner's dates). */
const FIRST = '1950-01-01';
const LAST = '2100-12-31';

/**
 * A date typed as DD/MM/YYYY, or picked on a small calendar with month and year selects (ADR
 * 0079). The value stays 'YYYY-MM-DD' ('' for none). What is typed is taken on Enter or when the
 * field is left, if it is a real date within `min`–`max` and, given `days` (a symbol's days with
 * bars), one of them; else the field is marked and says why. The calendar offers the same days.
 */
export function DateField({
  label,
  value,
  onChange,
  min,
  max,
  days,
  optional = false,
  id,
  className,
}: {
  /** The field's name: the input's accessible name, and the calendar's. */
  label: string;
  value: string;
  onChange: (day: string) => void;
  min?: string | undefined;
  max?: string | undefined;
  days?: readonly string[] | undefined;
  /** Can be emptied ('' then means none). */
  optional?: boolean;
  id?: string;
  className?: string | undefined;
}) {
  // What is being typed (null: the value is shown) and whether the last attempt was rejected.
  const [draft, setDraft] = useState<string | null>(null);
  // Why the last attempt was rejected (null: it was not).
  const [problem, setProblem] = useState<string | null>(null);
  const invalid = problem !== null;
  const errorId = useId();
  const text = draft ?? (value === '' ? '' : formatDay(value));
  const range = useMemo(() => days ?? daysBetween(min ?? FIRST, max ?? LAST), [days, min, max]);
  const offered = useMemo(() => new Set(days), [days]);

  const take = (day: string) => {
    setDraft(null);
    setProblem(null);
    if (day !== value) onChange(day);
  };
  const commit = () => {
    if (draft === null) return;
    if (draft.trim() === '' && optional) {
      take('');
      return;
    }
    const day = parseDay(draft);
    if (day === null) setProblem('Not a date: type it as DD/MM/YYYY.');
    else if ((min !== undefined && day < min) || (max !== undefined && day > max)) {
      setProblem(`Choose a date from ${formatDay(min ?? FIRST)} to ${formatDay(max ?? LAST)}.`);
    } else if (days !== undefined && !offered.has(day)) {
      setProblem(
        `${formatDay(day)} is not offered (a weekend or a day with no bars): pick a day on the calendar.`,
      );
    } else take(day);
  };

  return (
    <span className={styles.field}>
      <input
        id={id}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        className={[styles.input, className].filter(Boolean).join(' ')}
        aria-label={label}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? errorId : undefined}
        placeholder="DD/MM/YYYY"
        value={text}
        onChange={(event) => {
          setDraft(maskDay(event.target.value, text));
          setProblem(null);
        }}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault();
            commit();
          } else if (event.key === 'Escape' && draft !== null) {
            event.stopPropagation(); // undo the typing, not close a dialog
            setDraft(null);
            setProblem(null);
          }
        }}
      />
      <DatePicker
        iconOnly
        floating
        label={`Choose ${label} on a calendar`}
        days={range}
        value={value === '' ? undefined : value}
        onPick={take}
      />
      {invalid && (
        <span id={errorId} className={styles.error} role="alert">
          {problem}
        </span>
      )}
    </span>
  );
}
