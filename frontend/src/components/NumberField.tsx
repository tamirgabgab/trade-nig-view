import { useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import fieldStyles from './Field.module.css';
import { rangeProblem, type NumberKind } from './formatNumber.ts';
import { NumberInput } from './NumberInput.tsx';
import { useHeldSubmit } from './useHeldSubmit.ts';

/**
 * A labelled number input that can be cleared and retyped (UX2): the label above it, its unit
 * inside it. The typed text is kept while editing and committed on Enter or when the field is
 * left, if it is a number within the bounds; else the text stays, the field is marked and says
 * why under it until it is fixed (Escape brings the stored value back), and its form is not sent.
 * With `onClear` it may be empty (TX3): `value` is then null, and `placeholder` says what is used.
 */
export function NumberField({
  label,
  text = label,
  unit,
  value,
  min,
  max,
  above,
  step,
  kind,
  inline = false,
  placeholder,
  onClear,
  onCommit,
}: {
  /** The accessible name; also the visible label unless `text` is given. */
  label: string;
  /** The visible label when the name says more (a unit it carries: "Risk %" shows "Risk"). */
  text?: string;
  /** Shown inside the field (₪, $, %, bps): see NumberInput. */
  unit?: string | undefined;
  value: number | null;
  /** What it holds (its width, UX1): see NumberInput. */
  kind?: NumberKind | undefined;
  /** Inclusive lower bound. */
  min?: number | undefined;
  max: number;
  /** Exclusive lower bound: the value must be greater (a capital, a risk). */
  above?: number | undefined;
  step: number;
  /** In a one-line toolbar: the label beside the field, not above it. */
  inline?: boolean;
  placeholder?: string | undefined;
  onClear?: () => void;
  onCommit: (value: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // A value changed from outside (another profile, a loaded board) drops what was typed.
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    setShown(value);
    setDraft(null);
    setProblem(null);
  }
  const input = useRef<HTMLInputElement>(null);
  useHeldSubmit(input);
  const bounds = { min, max, above };
  const empty = (typed: string) => typed.trim() === '';
  /** Half a number ("-", "1e"): the input gives it as empty, and in an empty field tells no one. */
  const half = () => input.current?.validity.badInput === true;
  const check = (typed: string) => {
    if (!empty(typed)) return rangeProblem(Number(typed), bounds);
    return onClear !== undefined && !half() ? null : rangeProblem(Number.NaN, bounds);
  };

  /** Takes what is typed, if it fits; false when it is refused. */
  const commit = (): boolean => {
    const why = draft === null && !half() ? null : check(draft ?? '');
    setProblem(why);
    if (why !== null) return false;
    if (draft === null) return true;
    if (empty(draft)) onClear?.();
    else onCommit(Number(draft));
    setDraft(null);
    return true;
  };
  return (
    <label className={inline ? `${fieldStyles.field} ${fieldStyles.inline}` : fieldStyles.field}>
      {text}
      <NumberInput
        ref={input}
        kind={kind}
        aria-label={label}
        unit={unit}
        min={min ?? above}
        max={max}
        step={step}
        placeholder={placeholder}
        value={draft ?? value ?? ''}
        problem={problem}
        onChange={(event) => {
          setDraft(event.target.value);
          // A refused value's error goes the moment the typed text fits.
          if (problem !== null && check(event.target.value) === null) setProblem(null);
        }}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            // Taken, a form is sent as usual: flushSync first, so its onSubmit sees the value.
            if (!flushSync(commit)) event.preventDefault();
          } else if (event.key === 'Escape' && (draft !== null || half())) {
            event.stopPropagation(); // undo the typing, not close a dialog
            if (half()) event.currentTarget.value = ''; // React sees no change from empty to empty
            setDraft(null);
            setProblem(null);
          }
        }}
      />
    </label>
  );
}
