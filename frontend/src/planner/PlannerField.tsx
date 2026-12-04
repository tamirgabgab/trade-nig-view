import { useId, type ReactNode } from 'react';

import fieldStyles from '../components/Field.module.css';
import { PlannerNumber, type PlannerNumberProps } from './PlannerNumber.tsx';

/** A number field with its label above it (UX2). `label` is its accessible name; `text` the
 * visible label when the name says more (its unit: "Rent ₪ a month" shows "Rent a month" and ₪
 * inside the field). A run's error about it (`problem`) is shown under it. */
export function PlannerField({
  text,
  problem,
  ...props
}: PlannerNumberProps & { text?: string; problem?: ReactNode }) {
  const errorId = useId();
  const invalid = problem !== null && problem !== undefined;
  return (
    <label className={fieldStyles.field}>
      {text ?? props.label}
      <PlannerNumber {...props} describedBy={invalid ? errorId : undefined} />
      {invalid && (
        <span id={errorId} className={fieldStyles.error} role="alert">
          {problem}
        </span>
      )}
    </label>
  );
}
