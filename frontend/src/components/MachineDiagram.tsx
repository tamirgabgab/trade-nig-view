import { type PointerEvent, useMemo, useRef, useState } from 'react';

import type { StateCover } from '../api/machine.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { MachineBox } from './MachineBox.tsx';
import { type MachineDraft, mayGo } from './machineDraft.ts';
import styles from './MachineDiagram.module.css';
import { GAP, HEAD, layOut, ownerOf, type Part } from './machineLayout.ts';
import type { Standing } from './machineText.ts';

/** A press that moves this far, px, drags the arrow. */
const DRAG = 4;

/** An arrow taken by its row's end. */
interface Drag {
  part: Part;
  /** Where it was taken, and where it is in the arrows' own place (null: not moved yet). */
  start: readonly [number, number];
  end: readonly [number, number] | null;
  /** The state under it, if it may go there. */
  to: number | null;
}

/**
 * A state machine as a drawing (LK15, ADR 0243): its states one under another, in each its rows with
 * how often each moved it on, and an arrow from a row to the state it leads to, dashed for a time
 * limit. The state it is in stands out, and the row that moved it on the bar shown. A click on a
 * line picks it. With `onWire` it is edited: a row's arrow is dragged from the row's end to a state.
 */
export function MachineDiagram({
  draft,
  label,
  cover,
  waits = false,
  stands,
  picked,
  onPick,
  onWire,
}: {
  draft: MachineDraft;
  label: string;
  /** The counts of each state, Idle's first (null: not counted). */
  cover: readonly StateCover[] | null;
  /** They are of the machine as it was, until the next ones are in. */
  waits?: boolean;
  /** Where it is on the bar shown (null: no bar). */
  stands: Standing | null;
  picked: Part | null;
  onPick: (part: Part) => void;
  /** A row's arrow let go on a state. */
  onWire?: (part: Part, to: number) => void;
}) {
  const unit = useSettingsStore((s) => s.textScale);
  const edited = onWire !== undefined;
  const { boxes, nets, ways, middles, gutter } = useMemo(
    () => layOut(draft, unit, edited),
    [draft, unit, edited],
  );
  const [over, setOver] = useState<Part | null>(null);
  const arrows = useRef<SVGSVGElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);

  const pull = (event: PointerEvent, part: Part) => {
    if (event.button !== 0) return;
    event.preventDefault(); // it marks no text on its way
    event.currentTarget.setPointerCapture(event.pointerId);
    setDrag({ part, start: [event.clientX, event.clientY], end: null, to: null });
  };
  const move = (event: PointerEvent) => {
    const box = arrows.current?.getBoundingClientRect();
    if (drag === null || box === undefined) return;
    const { clientX: x, clientY: y } = event;
    if (drag.end === null && Math.hypot(x - drag.start[0], y - drag.start[1]) < DRAG) return;
    const under = document.elementFromPoint(x, y)?.closest('[data-state]');
    const to = Number(under?.getAttribute('data-state') ?? NaN);
    const fits =
      Number.isFinite(to) && mayGo(Number(ownerOf(drag.part)), to, drag.part.endsWith('limit'));
    setDrag({ ...drag, end: [x - box.left, y - box.top], to: fits ? to : null });
  };
  const letGo = () => {
    setDrag(null);
    if (drag === null) return;
    if (drag.end === null) onPick(drag.part);
    else if (drag.to !== null) onWire?.(drag.part, drag.to);
  };

  const hot = [...new Set([over, picked])].flatMap((part) =>
    part === null ? [] : (ways.get(part) ?? []),
  );
  const moved = stands?.moved == null ? undefined : ways.get(stands.moved);
  return (
    <div
      className={styles.diagram}
      role="group"
      aria-label={label}
      aria-busy={waits}
      onPointerMove={move}
      onPointerUp={letGo}
      onPointerCancel={() => {
        setDrag(null);
      }}
    >
      <ol className={styles.boxes} style={{ gap: GAP, marginRight: gutter }}>
        {boxes.map((parts) => (
          <MachineBox
            key={parts[0]}
            draft={draft}
            parts={parts}
            cover={cover}
            stands={stands}
            picked={picked}
            onPick={onPick}
            onOver={setOver}
            unit={unit}
            onPull={edited ? pull : null}
            ways={ways}
            target={drag?.to != null && parts[0] === String(drag.to)}
          />
        ))}
      </ol>
      <svg ref={arrows} className={styles.arrows} style={{ width: gutter }} aria-hidden="true">
        {nets.map((net) => (
          <g
            key={`${String(net.to)} ${String(net.limit)}`}
            className={net.limit ? styles.limit : undefined}
          >
            <path d={net.d} />
            <path
              className={styles.head}
              d={`M0 ${String(net.y)}l${String(HEAD * unit)} ${String(-3.5 * unit)}v${String(7 * unit)}z`}
            />
          </g>
        ))}
        {hot.map((d) => (
          <path key={d} className={styles.hot} d={d} />
        ))}
        {moved !== undefined && <path className={styles.way} d={moved} />}
        {drag?.end != null && (
          <path
            className={styles.dragged}
            d={`M0 ${String(middles.get(drag.part) ?? 0)}L${drag.end.map(String).join(' ')}`}
          />
        )}
      </svg>
    </div>
  );
}
