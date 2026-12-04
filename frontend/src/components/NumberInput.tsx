import {
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type InputHTMLAttributes,
} from 'react';

import { groupThousands, kindWidth, type NumberKind } from './formatNumber.ts';
import styles from './NumberInput.module.css';

interface NumberInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  value: string | number;
  /** What it holds: the field is at least wide enough for the kind's widest value (UX1); a %
   *  field is a percent and the rest counts, unless given. */
  kind?: NumberKind | undefined;
  /** Shown inside the field, on the right (₪, %, $). */
  unit?: string | undefined;
  /** For the wrapper, e.g. to take the width of its cell. */
  boxClassName?: string | undefined;
}

/**
 * A native number input (keyboard, screen readers and the tests keep its spinbutton) that shows
 * thousands separators while it is not being edited, and an optional unit inside it. The number
 * is right-aligned, without spin buttons (the arrow keys still step it), in a field at least as
 * wide as its kind needs. The grouped text is an aria-hidden layer over the input, whose own text
 * turns transparent; focus removes the layer, so the raw number is what is edited. A value wider
 * than the field shows its leading digits, grouped, cut with an ellipsis, and the whole value as
 * the field's title.
 */
export function NumberInput({
  value,
  unit,
  kind = unit === '%' ? 'percent' : 'count',
  boxClassName,
  title,
  onFocus,
  onBlur,
  ...props
}: NumberInputProps) {
  const [editing, setEditing] = useState(false);
  // The grouped value is wider than the field (cut): the title then says it whole.
  const [cut, setCut] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const layer = useRef<HTMLSpanElement>(null);
  const text = String(value);
  const grouped =
    !editing && text.trim() !== '' && Math.abs(Number(value)) >= 1000 ? groupThousands(text) : null;

  // The layer sits where the input draws its text: inside its border and padding. Measured again
  // when the field resizes (a narrower panel, a larger font).
  useLayoutEffect(() => {
    const field = input.current;
    const shownIn = layer.current;
    if (grouped === null || !field || !shownIn) {
      setCut(false);
      return;
    }
    const measure = () => {
      const style = getComputedStyle(field);
      const px = (a: string, b: string) =>
        `${String((parseFloat(a) || 0) + (parseFloat(b) || 0))}px`;
      shownIn.style.left = px(style.paddingLeft, style.borderLeftWidth);
      shownIn.style.right = px(style.paddingRight, style.borderRightWidth);
      const shown = shownIn.firstElementChild;
      setCut(shown instanceof HTMLElement && shown.scrollWidth > shownIn.clientWidth);
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure);
    observer.observe(field);
    return () => {
      observer.disconnect();
    };
  }, [grouped]);

  return (
    <span
      className={[styles.box, boxClassName].filter(Boolean).join(' ')}
      data-kind={kind}
      data-unit={unit}
      style={{ '--number-width': kindWidth(kind, unit !== undefined) } as CSSProperties}
    >
      <input
        {...props}
        ref={input}
        type="number"
        value={value}
        title={
          cut && grouped !== null ? `${grouped}${unit === undefined ? '' : ` ${unit}`}` : title
        }
        data-grouped={grouped === null ? undefined : ''}
        onFocus={(event) => {
          setEditing(true);
          onFocus?.(event);
        }}
        onBlur={(event) => {
          setEditing(false);
          onBlur?.(event);
        }}
      />
      {grouped !== null && (
        <span
          ref={layer}
          className={styles.grouped}
          data-cut={cut ? '' : undefined}
          aria-hidden="true"
        >
          <span>{grouped}</span>
        </span>
      )}
      {unit !== undefined && (
        <span className={styles.unit} aria-hidden="true">
          {unit}
        </span>
      )}
    </span>
  );
}
