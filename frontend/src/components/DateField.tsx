import { useId, useMemo, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import { formatDay } from './calendar.ts';
import styles from './DateField.module.css';
import fieldStyles from './Field.module.css';
import { DatePicker } from './DatePicker.tsx';
import { daysBetween, maskDay, parseDay } from './dateText.ts';
import { useHeldSubmit } from './useHeldSubmit.ts';

/** The calendar's range when a field gives none (the Planner's dates). */
const FIRST = '1950-01-01';
const LAST = '2100-12-31';
// Every day of that range, built once for all the fields that use it (some 55,000 days).
let everyDay: string[] | undefined;

/**
 * A date typed as DD/MM/YYYY, or picked on a small calendar with month and year selects (ADR
 * 0079). The value stays 'YYYY-MM-DD' ('' for none). What is typed is taken on Enter or when the
 * field is left, if it is a real date within `min`–`max` and, given `days` (a symbol's days with
 * bars), one of them; else the field is marked and says why, and its form is not sent. Enter
 * takes the date and sends the form, as a native date input does. The calendar offers the same
 * days.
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
  describedBy,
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
  id?: string | undefined;
  className?: string | undefined;
  /** The id of an error about the field shown by its parent (a run's): it marks the field
   * invalid, as its own errors do. */
  describedBy?: string | undefined;
}) {
  // What is being typed (null: the value is shown) and whether the last attempt was rejected.
  const [draft, setDraft] = useState<string | null>(null);
  // Why the last attempt was rejected (null: it was not).
  const [problem, setProblem] = useState<string | null>(null);
  const invalid = problem !== null;
  const errorId = useId();
  const text = draft ?? (value === '' ? '' : formatDay(value));
  const range = useMemo(
    () =>
      days?.filter((d) => (min === undefined || d >= min) && (max === undefined || d <= max)) ??
      (min === undefined && max === undefined
        ? (everyDay ??= daysBetween(FIRST, LAST))
        : daysBetween(min ?? FIRST, max ?? LAST)),
    [days, min, max],
  );
  const offered = useMemo(() => new Set(days), [days]);
  const inputRef = useRef<HTMLInputElement>(null);
  // Whether the last attempt was rejected, read by the form's submit (a ref: it is set on blur,
  // just before a click on the form's button sends it).
  const rejected = useRef(false);

  // A form is not sent while a date it shows was rejected: it would go with the previous date.
  useHeldSubmit(inputRef, rejected);

  const take = (day: string) => {
    rejected.current = false;
    setDraft(null);
    setProblem(null);
    if (day !== value) onChange(day);
  };
  /** The day a text names, or why it is refused. */
  const read = (typed: string): { day: string } | { why: string } => {
    if (typed.trim() === '' && optional) return { day: '' };
    const day = parseDay(typed);
    if (day === null) return { why: 'Not a date: type it as DD/MM/YYYY.' };
    if ((min !== undefined && day < min) || (max !== undefined && day > max)) {
      return { why: `Choose a date from ${formatDay(min ?? FIRST)} to ${formatDay(max ?? LAST)}.` };
    }
    if (days !== undefined && !offered.has(day)) {
      return {
        why: `${formatDay(day)} is not offered (a weekend or a day with no bars): pick a day on the calendar.`,
      };
    }
    return { day };
  };
  /** Takes what is typed, if it is a date the field offers; false when it is refused. */
  const commit = (): boolean => {
    if (draft === null) return true;
    const got = read(draft);
    if ('why' in got) {
      rejected.current = true;
      setProblem(got.why);
      return false;
    }
    take(got.day);
    return true;
  };

  return (
    <span className={styles.field}>
      <span className={styles.box}>
        <input
          ref={inputRef}
          id={id}
          type="text"
          inputMode="numeric"
          autoComplete="off"
          className={[styles.input, className].filter(Boolean).join(' ')}
          aria-label={label}
          aria-invalid={invalid || describedBy !== undefined || undefined}
          aria-describedby={invalid ? errorId : describedBy}
          placeholder="DD/MM/YYYY"
          value={text}
          onChange={(event) => {
            const next = maskDay(event.target.value, text);
            setDraft(next);
            // A refused date's error stays until the typed text is a date the field takes (UX2).
            if (problem !== null && 'day' in read(next)) {
              rejected.current = false;
              setProblem(null);
            }
          }}
          onBlur={() => {
            commit();
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              // Taken, the form is sent as usual: flushSync first, so its onSubmit sees the new date.
              if (!flushSync(commit)) event.preventDefault();
            } else if (event.key === 'Escape' && draft !== null) {
              event.stopPropagation(); // undo the typing, not close a dialog
              rejected.current = false;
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
      </span>
      {invalid && (
        <span id={errorId} className={fieldStyles.error} role="alert">
          {problem}
        </span>
      )}
    </span>
  );
}
