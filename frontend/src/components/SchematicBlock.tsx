import styles from './Schematic.module.css';
import type { Box } from './schematicLayout.ts';
import { type BlockValue, inWords } from './schematicText.ts';

/** A gate's outline (ANSI) in its box, and XOR's second back. */
function outline({ shape, x, y, w, h }: Box): { body: string; back: string | null } {
  const path = (...parts: (string | number)[]) => parts.join(' ');
  const [right, middle, bottom] = [x + w, y + h / 2, y + h];
  if (shape === 'and') {
    const flat = x + 0.45 * w;
    const arc = path('A', 0.55 * w, h / 2, 0, 0, 1, flat, bottom);
    return { body: path('M', x, y, 'H', flat, arc, 'H', x, 'Z'), back: null };
  }
  if (shape === 'not') {
    const tip = right - 0.17 * w; // the bubble's room
    return { body: path('M', x, y, 'L', tip, middle, 'L', x, bottom, 'Z'), back: null };
  }
  const hollow = (left: number) => path('Q', left + 0.25 * w, middle, left, y);
  const left = shape === 'xor' ? x + 0.13 * w : x;
  const shoulder = left + 0.55 * w;
  const nose = path('Q', shoulder, y, right, middle, 'Q', shoulder, bottom, left, bottom);
  return {
    body: path('M', left, y, nose, hollow(left), 'Z'),
    back: shape === 'xor' ? path('M', x, bottom, hollow(x)) : null,
  };
}

/** One block of the schematic (LK12): a gate's shape, or a box with its name, its pins and, for a
 *  number, its value; what is written in the rule stands at its pin, a true/false over its wire. */
export function SchematicBlock({
  box,
  text,
  value,
  number,
  memory,
  unit,
  selected,
  current,
  state,
  onSelect,
  fold,
  onFold,
}: {
  box: Box;
  /** The whole part of the rule. */
  text: string;
  value: BlockValue;
  number: boolean;
  /** A flip-flop, whose output is Q. */
  memory: boolean;
  /** The text size's factor. */
  unit: number;
  selected: boolean;
  /** The one the Tab key stops at. */
  current: boolean;
  /** A wire's class by the block it comes from. */
  state: (block: number) => string | undefined;
  onSelect: () => void;
  /** The button that opens or folds its parts (null: none). */
  fold: { label: string; sign: string } | null;
  onFold: () => void;
}) {
  const { x, y, w, h, out, pins } = box;
  const words = inWords(value);
  const gate = box.shape === 'box' ? null : outline(box);
  const small = 5 * unit;
  const row = 16 * unit;
  const half = h / 2;
  // A named pin starts under the label; without any, the label (and value) is in the middle.
  const named = pins.some((p) => p.role !== null);
  const head = named ? y + 4 * unit : y + half - (number ? row : row / 2);
  const press = (event: { key: string; preventDefault: () => void }, run: () => void) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    run();
  };
  return (
    <>
      <g
        className={`${styles.block ?? ''} ${selected ? (styles.selected ?? '') : ''}`}
        data-block={box.id}
        role="button"
        tabIndex={current ? 0 : -1}
        aria-pressed={selected}
        aria-label={words === '' ? text : `${text}: ${words}`}
        onClick={onSelect}
        onKeyDown={(event) => {
          press(event, onSelect);
        }}
      >
        <title aria-hidden="true">{text}</title>
        {gate !== null &&
          pins.map((p, i) => (
            // A curved back is a few px past the pins: the wire goes on under it.
            <path
              key={i}
              className={`${styles.stub ?? ''} ${(p.block === null ? undefined : state(p.block)) ?? ''}`}
              d={`M${String(p.x)} ${String(p.y)}H${String(p.x + 0.3 * w)}`}
            />
          ))}
        {gate === null ? (
          <rect className={styles.shape} x={x} y={y} width={w} height={h} rx={4 * unit} />
        ) : (
          <path className={styles.shape} d={gate.body} />
        )}
        {gate?.back != null && <path className={styles.back} d={gate.back} />}
        {box.shape === 'not' && (
          <circle className={styles.shape} cx={x + 0.915 * w} cy={y + half} r={0.085 * w} />
        )}
        {gate === null && (
          <text
            aria-hidden="true"
            className={styles.label}
            x={x + w / 2}
            y={head + 0.75 * row}
            textAnchor="middle"
          >
            {box.label}
          </text>
        )}
        {number && value.text !== '' && (
          <text
            aria-hidden="true"
            className={styles.value}
            x={x + w / 2}
            y={head + 1.75 * row}
            textAnchor="middle"
            // A number wider than its box is drawn narrower, never cut.
            {...(value.text.length * 7.3 * unit > w - 8 * unit
              ? { textLength: w - 8 * unit, lengthAdjust: 'spacingAndGlyphs' }
              : {})}
          >
            {value.text}
          </text>
        )}
        {pins.map((p, i) => (
          <g key={i}>
            {p.text !== null && (
              <text
                aria-hidden="true"
                className={styles.constant}
                x={p.x - small}
                y={p.y + 4 * unit}
                textAnchor="end"
              >
                {p.text}
              </text>
            )}
            {p.role !== null && (
              <text aria-hidden="true" className={styles.pin} x={p.x + small} y={p.y + 4 * unit}>
                {p.role}
              </text>
            )}
          </g>
        ))}
        {memory && !box.folded && (
          <text
            aria-hidden="true"
            className={styles.pin}
            x={x + w - small}
            y={out.y + 4 * unit}
            textAnchor="end"
          >
            Q
          </text>
        )}
        {!number && value.text !== '' && (
          <text
            aria-hidden="true"
            className={`${styles.bit ?? ''} ${state(box.id) ?? ''}`}
            x={out.x + 3 * unit}
            y={out.y - 4 * unit}
          >
            {value.text}
          </text>
        )}
      </g>
      {fold !== null && (
        <g
          className={styles.fold}
          role="button"
          tabIndex={current ? 0 : -1}
          aria-label={fold.label}
          onClick={onFold}
          onKeyDown={(event) => {
            press(event, onFold);
          }}
        >
          <title aria-hidden="true">{fold.label}</title>
          <rect
            x={x - (box.folded ? 32 : 13) * unit}
            y={box.folded ? out.y - 12 * unit : y - 20 * unit}
            width={(box.folded ? 28 : 24) * unit}
            height={24 * unit}
            rx={4 * unit}
          />
          <text
            aria-hidden="true"
            x={x - (box.folded ? 18 : 1) * unit}
            y={(box.folded ? out.y : y - 8 * unit) + 4 * unit}
            textAnchor="middle"
          >
            {fold.sign}
          </text>
        </g>
      )}
    </>
  );
}
