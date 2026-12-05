import { useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import panel from '../components/IndicatorSettingsPanel.module.css';
import { rangeProblem, type NumberKind } from '../components/formatNumber.ts';
import { NumberInput } from '../components/NumberInput.tsx';
import { useHeldSubmit } from '../components/useHeldSubmit.ts';

/** The largest number the backend takes in a body (ADR 0056): a field never goes past it. */
export const LARGEST = 1e15;

export interface PlannerNumberProps {
  /** The accessible name (the column header or the label next to it is the visible one). */
  label: string;
  value: number;
  /** Inclusive bounds. */
  min?: number;
  max?: number;
  step?: number;
  disabled?: boolean;
  /** Shown inside the field (₪, %, bps): given, never read from the label (UX2). */
  unit?: string | undefined;
  /** What it holds (its least width, UX1): see NumberInput; every money field says `money`. */
  kind?: NumberKind | undefined;
  id?: string | undefined;
  /** The id of an error shown about the field (a run's): it is then marked invalid. */
  describedBy?: string | undefined;
  onChange: (value: number) => void;
}

/**
 * A number input that can be cleared and retyped: the typed text is kept while editing and
 * every number in [min, max] is applied at once. A field left holding anything else (empty, out
 * of range) keeps the text, says why under it until it is fixed (UX2) and holds its form; the
 * value applied is the one from before the edit, never a typed prefix.
 */
export function PlannerNumber({
  label,
  value,
  min = 0,
  max = LARGEST,
  step = 1,
  disabled = false,
  unit,
  kind,
  id,
  describedBy,
  onChange,
}: PlannerNumberProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // The value before the edit, put back for a typed prefix (2 of 250) or on Escape.
  const before = useRef(value);
  // The last value applied while typing: a typed prefix is taken back from it.
  const [applied, setApplied] = useState(value);
  // A new value that is not the one applied comes from outside (the other option, a scenario
  // loaded): it drops what was typed.
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    setShown(value);
    if (value !== applied) {
      setApplied(value);
      setDraft(null);
      setProblem(null);
    }
  }
  const apply = (next: number) => {
    setApplied(next);
    onChange(next);
  };
  const input = useRef<HTMLInputElement>(null);
  useHeldSubmit(input);
  const check = (typed: string) => {
    const n = typed.trim() === '' ? Number.NaN : Number(typed);
    // A count (years, grants, worlds) is whole: the endpoints take integers only.
    return (
      rangeProblem(n, { min, max }) ??
      (kind === 'count' && !Number.isInteger(n) ? 'Enter a whole number.' : null)
    );
  };
  return (
    <NumberInput
      ref={input}
      className={panel.control}
      boxClassName={panel.control}
      unit={unit}
      kind={kind}
      aria-label={label}
      id={id}
      aria-invalid={describedBy !== undefined || undefined}
      aria-describedby={describedBy}
      min={min}
      max={max}
      step={step}
      disabled={disabled}
      value={draft ?? String(value)}
      problem={problem}
      onFocus={() => {
        if (draft === null) before.current = value;
      }}
      onChange={(event) => {
        const typed = event.target.value;
        setDraft(typed);
        if (check(typed) === null) {
          setProblem(null);
          apply(Number(typed));
        } else if (applied !== before.current) {
          apply(before.current); // a typed prefix (2 of 250) is not left applied
        }
      }}
      onBlur={() => {
        if (draft === null) return;
        const why = check(draft);
        setProblem(why);
        if (why === null) setDraft(null);
      }}
      onKeyDown={(event) => {
        if (event.key === 'Enter' && draft !== null) {
          // Marked before the form's submit, which a refused value holds.
          flushSync(() => {
            setProblem(check(draft));
          });
        } else if (event.key === 'Escape' && draft !== null) {
          event.stopPropagation(); // undo the typing, not close a dialog
          setDraft(null);
          setProblem(null);
          if (applied !== before.current) apply(before.current);
        }
      }}
    />
  );
}
