import { useRef, useState } from 'react';

import panel from '../components/IndicatorSettingsPanel.module.css';
import type { NumberKind } from '../components/formatNumber.ts';
import { NumberInput } from '../components/NumberInput.tsx';

/** The largest number the backend takes in a body (ADR 0056): a field never goes past it. */
export const LARGEST = 1e15;

export interface PlannerNumberProps {
  /** The accessible name (the column header or the label next to it is the visible one). */
  label: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  disabled?: boolean;
  /** Shown inside the field (₪, %): see NumberInput. */
  unit?: string | undefined;
  /** What it holds (its least width, UX1): a % field is a percent and the rest counts, unless
   *  given; every money field says `money`. */
  kind?: NumberKind | undefined;
  id?: string | undefined;
  /** The id of an error shown about the field: it is then marked invalid. */
  describedBy?: string | undefined;
  onChange: (value: number) => void;
}

/**
 * A number input that can be cleared and retyped: the typed text is kept while editing and
 * every number in [min, max] is applied at once. If the field is left holding anything else
 * (empty, out of range), the value from before the edit comes back, never a typed prefix.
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
  const before = useRef(value);
  const valid = (typed: number) => Number.isFinite(typed) && typed >= min && typed <= max;
  return (
    <NumberInput
      className={panel.control}
      boxClassName={panel.control}
      unit={unit}
      kind={kind ?? (unit === '%' ? 'percent' : 'count')}
      aria-label={label}
      id={id}
      aria-invalid={describedBy !== undefined || undefined}
      aria-describedby={describedBy}
      min={min}
      max={max}
      step={step}
      disabled={disabled}
      value={draft ?? String(value)}
      onFocus={() => {
        before.current = value;
      }}
      onChange={(event) => {
        setDraft(event.target.value);
        if (valid(event.target.valueAsNumber)) onChange(event.target.valueAsNumber);
      }}
      onBlur={() => {
        if (draft !== null && !valid(Number(draft === '' ? Number.NaN : draft))) {
          onChange(before.current);
        }
        setDraft(null);
      }}
    />
  );
}
