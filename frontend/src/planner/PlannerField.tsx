import { useId, type ReactNode } from 'react';

import { splitUnit } from '../components/formatNumber.ts';
import styles from './Planner.module.css';
import { PlannerNumber, type PlannerNumberProps } from './PlannerNumber.tsx';

/** A labelled number field; `text` is the visible label when the accessible one is longer. A label
 * that ends in its unit ("Price ₪") shows the unit inside the field instead (G0). A run's error
 * about it (`problem`) is shown under it. */
export function PlannerField({
  text,
  problem,
  ...props
}: PlannerNumberProps & { text?: string; problem?: ReactNode }) {
  const [words, unit] = splitUnit(text ?? props.label);
  const errorId = useId();
  const invalid = problem !== null && problem !== undefined;
  return (
    <label>
      {words}
      <PlannerNumber unit={unit} {...props} describedBy={invalid ? errorId : undefined} />
      {invalid && (
        <span id={errorId} className={styles.fieldError} role="alert">
          {problem}
        </span>
      )}
    </label>
  );
}
