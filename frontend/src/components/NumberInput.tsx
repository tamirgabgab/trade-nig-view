import { useLayoutEffect, useRef, useState, type InputHTMLAttributes } from 'react';

import { groupThousands } from './formatNumber.ts';
import styles from './NumberInput.module.css';

interface NumberInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  value: string | number;
  /** Shown inside the field, on the right (₪, %, $); the number is then right-aligned. */
  unit?: string | undefined;
  /** For the wrapper, e.g. to take the width of its cell. */
  boxClassName?: string | undefined;
}

/**
 * A native number input (keyboard, screen readers and the tests keep its spinbutton) that shows
 * thousands separators while it is not being edited, and an optional unit inside it. The grouped
 * text is an aria-hidden layer over the input, whose own text turns transparent; focus removes the
 * layer, so the raw number is what is edited.
 */
export function NumberInput({
  value,
  unit,
  boxClassName,
  onFocus,
  onBlur,
  ...props
}: NumberInputProps) {
  const [editing, setEditing] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const layer = useRef<HTMLSpanElement>(null);
  const number = typeof value === 'number' ? value : Number(value);
  const grouped =
    !editing && String(value).trim() !== '' && Math.abs(number) >= 1000
      ? groupThousands(String(value))
      : null;

  // The layer sits where the input draws its text: inside its border and padding, same alignment.
  useLayoutEffect(() => {
    if (grouped === null || !input.current || !layer.current) return;
    const style = getComputedStyle(input.current);
    const px = (a: string, b: string) => `${String((parseFloat(a) || 0) + (parseFloat(b) || 0))}px`;
    layer.current.style.left = px(style.paddingLeft, style.borderLeftWidth);
    layer.current.style.right = px(style.paddingRight, style.borderRightWidth);
    layer.current.style.justifyContent = style.textAlign === 'right' ? 'flex-end' : 'flex-start';
  });

  return (
    <span className={[styles.box, boxClassName].filter(Boolean).join(' ')} data-unit={unit}>
      <input
        {...props}
        ref={input}
        type="number"
        value={value}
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
        <span ref={layer} className={styles.grouped} aria-hidden="true">
          {grouped}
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
