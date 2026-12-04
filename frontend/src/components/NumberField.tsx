import { useState } from 'react';

import styles from './ForecastPanel.module.css';
import { splitUnit, type NumberKind } from './formatNumber.ts';
import { NumberInput } from './NumberInput.tsx';

/**
 * A number input that can be cleared and retyped: the typed text is kept while editing and
 * committed on Enter or when the field is left, only if it is a number in [min, max] (else the
 * stored value comes back).
 */
export function NumberField({
  label,
  value,
  min,
  max,
  step,
  kind,
  onCommit,
}: {
  label: string;
  value: number;
  /** What it holds (its width, UX1): a % field is a percent and the rest counts, unless given. */
  kind?: NumberKind | undefined;
  /** Exclusive lower bound. */
  min: number;
  max: number;
  step: number;
  onCommit: (value: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  // "Risk %": the words beside the field, the % inside it; the name stays the whole label.
  const [text, unit] = splitUnit(label);
  const commit = () => {
    const v = Number(draft);
    if (draft !== null && draft.trim() !== '' && Number.isFinite(v) && v > min && v <= max) {
      onCommit(v);
    }
    setDraft(null);
  };
  return (
    <label className={styles.field}>
      {text}
      <NumberInput
        kind={kind ?? (unit === '%' ? 'percent' : 'count')}
        aria-label={unit === undefined ? undefined : label}
        unit={unit}
        min={min}
        max={max}
        step={step}
        value={draft ?? value}
        onChange={(event) => {
          setDraft(event.target.value);
        }}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === 'Enter') commit();
        }}
      />
    </label>
  );
}
