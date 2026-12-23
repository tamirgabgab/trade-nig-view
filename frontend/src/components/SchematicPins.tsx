import type { PointerEvent } from 'react';

import styles from './Schematic.module.css';
import { type Box, isEmpty } from './schematicLayout.ts';

/** What an edited block is wired by (LK13): its inputs, each a button that opens its list (an empty
 *  one is a dashed ring), and its output, from which a wire is dragged. */
export function SchematicPins({
  box,
  text,
  unit,
  fits,
  opened,
  onPin,
  onWire,
}: {
  box: Box;
  text: string;
  unit: number;
  /** While a wire is dragged: whether the pin takes it (null: none is). */
  fits: ((pin: number) => boolean) | null;
  /** The pin whose list is open. */
  opened: number | null;
  onPin: (pin: number) => void;
  /** A press on the output (null: it has none, the result). */
  onWire: ((event: PointerEvent<SVGElement>) => void) | null;
}) {
  const ring = 5 * unit;
  return (
    <>
      {box.pins.map((p, i) => {
        const empty = isEmpty(p);
        const room = (p.text === null ? 0 : p.text.length * 7.3 * unit) + 3 * ring;
        const label = `${p.role ?? `Input ${String(i + 1)}`} of ${text}`;
        const classes = [
          styles.handle,
          empty ? styles.empty : '',
          fits?.(p.pin) === true ? styles.fits : '',
          opened === p.pin ? styles.opened : '',
        ];
        return (
          <g
            key={p.pin}
            className={classes.filter(Boolean).join(' ')}
            role="button"
            tabIndex={-1}
            aria-label={empty ? `${label}: empty` : label}
            data-pin={`${String(box.id)} ${String(p.pin)}`}
            onClick={() => {
              onPin(p.pin);
            }}
          >
            <title aria-hidden="true">{empty ? 'Empty: add a block' : 'Change this input'}</title>
            <rect
              className={styles.hit}
              x={p.x - room}
              y={p.y - 9 * unit}
              width={room + 2 * unit}
              height={18 * unit}
            />
            <circle cx={p.x - (empty ? 1.4 : 0) * ring} cy={p.y} r={empty ? ring : 0.6 * ring} />
          </g>
        );
      })}
      {onWire !== null && (
        <g className={styles.source} data-out={box.id} onPointerDown={onWire}>
          <title>Drag a wire to an input</title>
          <circle className={styles.hit} cx={box.out.x} cy={box.out.y} r={2 * ring} />
          <circle cx={box.out.x} cy={box.out.y} r={0.8 * ring} />
        </g>
      )}
    </>
  );
}
