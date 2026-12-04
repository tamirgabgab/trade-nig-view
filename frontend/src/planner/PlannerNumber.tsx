import { useRef, useState } from 'react';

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
  const before = useRef(value);
  // The last value applied while typing: a typed prefix is taken back from it.
  const applied = useRef(value);
  const apply = (next: number) => {
    applied.current = next;
    onChange(next);
  };
  const input = useRef<HTMLInputElement>(null);
  const refused = useRef(false);
  useHeldSubmit(input, refused);
  const check = (typed: string) =>
    rangeProblem(typed.trim() === '' ? Number.NaN : Number(typed), { min, max });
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
        if (draft === null) before.current = applied.current = value;
      }}
      onChange={(event) => {
        const typed = event.target.value;
        setDraft(typed);
        if (check(typed) === null) {
          refused.current = false;
          setProblem(null);
          apply(Number(typed));
        } else if (applied.current !== before.current) {
          apply(before.current); // a typed prefix (2 of 250) is not left applied
        }
      }}
      onBlur={() => {
        if (draft === null) return;
        const why = check(draft);
        refused.current = why !== null;
        setProblem(why);
        if (why === null) setDraft(null);
      }}
      onKeyDown={(event) => {
        if (event.key === 'Enter' && draft !== null) {
          // Before the form's submit, which a refused value holds.
          const why = check(draft);
          refused.current = why !== null;
          setProblem(why);
        } else if (event.key === 'Escape' && draft !== null) {
          event.stopPropagation(); // undo the typing, not close a dialog
          refused.current = false;
          setDraft(null);
          setProblem(null);
          if (applied.current !== before.current) apply(before.current);
        }
      }}
    />
  );
}
