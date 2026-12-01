import { splitUnit } from '../components/formatNumber.ts';
import { PlannerNumber, type PlannerNumberProps } from './PlannerNumber.tsx';

/** A labelled number field; `text` is the visible label when the accessible one is longer. A label
 * that ends in its unit ("Price ₪") shows the unit inside the field instead (G0). */
export function PlannerField({ text, ...props }: PlannerNumberProps & { text?: string }) {
  const [words, unit] = splitUnit(text ?? props.label);
  return (
    <label>
      {words}
      <PlannerNumber unit={unit} {...props} />
    </label>
  );
}
