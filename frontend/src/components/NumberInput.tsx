import {
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type InputHTMLAttributes,
  type Ref,
} from 'react';

import fieldStyles from './Field.module.css';
import {
  amountMark,
  amountsHidden,
  groupThousands,
  isCurrency,
  kindWidth,
  moneySign,
  unitRoom,
  type NumberKind,
} from './formatNumber.ts';
import styles from './NumberInput.module.css';

interface NumberInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  value: string | number;
  /** What it holds: the field is at least wide enough for the kind's widest value (UX1); a %
   *  field is a percent and the rest counts, unless given. */
  kind?: NumberKind | undefined;
  /** Shown inside the field, on the right (₪, $, %, bps): given, never read from a label (UX2). */
  unit?: string | undefined;
  /** Why the typed value was refused (UX2): shown under the field, which is marked invalid, until
   *  it is fixed. */
  problem?: string | null | undefined;
  /** For the wrapper, e.g. to take the width of its cell. */
  boxClassName?: string | undefined;
  ref?: Ref<HTMLInputElement> | undefined;
}

/**
 * A native number input (keyboard, screen readers and the tests keep its spinbutton) that shows
 * thousands separators while it is not being edited, and an optional unit inside it. The number
 * is right-aligned, without spin buttons (the arrow keys still step it), in a field at least as
 * wide as its kind needs. The grouped text is an aria-hidden layer over the input, whose own text
 * turns transparent; focus removes the layer, so the raw number is what is edited. A value wider
 * than the field shows its leading digits, grouped, cut with an ellipsis, and the whole value as
 * the field's title. A `problem` is shown under the field, as DateField's (UX2). An amount (money,
 * a quantity, or a currency's sign that is no price) is dots until it is edited while Hide amounts is on (QW5,
 * `data-amount` in global.css).
 */
export function NumberInput({
  value,
  unit: given,
  kind = given === '%' ? 'percent' : 'count',
  boxClassName,
  problem,
  ref,
  title,
  onFocus,
  onBlur,
  ...props
}: NumberInputProps) {
  // ₪ or $ as Settings › Currency writes them (DEF2).
  const unit = given === undefined ? undefined : moneySign(given);
  const [editing, setEditing] = useState(false);
  // The grouped value is wider than the field (cut): the title then says it whole.
  const [cut, setCut] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const layer = useRef<HTMLSpanElement>(null);
  const errorId = useId();
  const invalid = problem !== null && problem !== undefined;
  const text = String(value);
  const amount = kind === 'money' || kind === 'quantity' || (kind !== 'price' && isCurrency(given));
  const grouped =
    !editing &&
    !(amount && amountsHidden()) &&
    kind !== 'year' &&
    text.trim() !== '' &&
    Math.abs(Number(value)) >= 1000
      ? groupThousands(text)
      : null;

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

  const style: CSSProperties & Record<string, string> = { '--number-width': kindWidth(kind, unit) };
  if (unit !== undefined) style['--unit-room'] = unitRoom(unit);
  return (
    <>
      <span
        className={[styles.box, boxClassName].filter(Boolean).join(' ')}
        data-kind={kind}
        data-unit={unit}
        style={style}
      >
        <input
          {...props}
          aria-invalid={invalid || props['aria-invalid']}
          aria-describedby={
            [invalid ? errorId : undefined, props['aria-describedby']].filter(Boolean).join(' ') ||
            undefined
          }
          data-refused={invalid ? '' : undefined}
          ref={(node) => {
            input.current = node;
            if (typeof ref === 'function') ref(node);
            else if (ref) ref.current = node;
          }}
          type="number"
          value={value}
          title={
            cut && grouped !== null ? `${grouped}${unit === undefined ? '' : ` ${unit}`}` : title
          }
          data-grouped={grouped === null ? undefined : ''}
          data-amount={amount ? amountMark(value) : undefined}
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
      {invalid && (
        <span id={errorId} className={fieldStyles.error} role="alert">
          {problem}
        </span>
      )}
    </>
  );
}
