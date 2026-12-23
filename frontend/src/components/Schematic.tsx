import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react';
import {
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';

import type { Block } from '../api/schematic.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { IconButton } from './IconButton.tsx';
import { plural } from './formatNumber.ts';
import styles from './Schematic.module.css';
import { SchematicBlock } from './SchematicBlock.tsx';
import { SchematicPins } from './SchematicPins.tsx';
import { folds as hasParts, layOutAll, type Line, reached } from './schematicLayout.ts';
import { valueOf } from './schematicText.ts';
import type { Folds } from './useFolds.ts';

/** The zoom that fits the drawing goes no smaller: its text would not be read. */
const FIT_LEAST = 0.6;
const LEAST = 0.5;
const MOST = 2;
const STEP = 1.25;
/** A press that moves this far, px, drags the drawing. */
const DRAG = 4;

const STATE_CLASS: Readonly<Record<string, string | undefined>> = {
  1: styles.true,
  0: styles.false,
  '-': styles.undecided,
};

const path = (lines: readonly Line[]) =>
  lines
    .map(([x0, y0, x1, y1]) => `M${String(x0)} ${String(y0)}L${String(x1)} ${String(y1)}`)
    .join('');

/** An input of a block, by its place among the block's pins. */
export interface PinRef {
  block: number;
  pin: number;
}

/** What an edited drawing does (LK13). */
export interface Wiring {
  /** The input whose list is open. */
  opened: PinRef | null;
  onPin: (pin: PinRef) => void;
  /** A wire let go on an input. */
  onWire: (pin: PinRef, source: number) => void;
  onRemove: (id: number) => void;
}

const NONE: readonly number[] = [];

/**
 * The gate schematic (LK12, ADR 0233): a rule's blocks from its inputs on the left to its result
 * on the right, each wire with the value it carries on one bar. Every block is a button: a click
 * marks its text, the arrows go along the wires. A block with parts folds. With `wiring` it is
 * edited (LK13): an input or a wire opens the input's list, a wire is dragged from a block's
 * output, Delete takes a block out.
 */
export function Schematic({
  blocks,
  root,
  loose = NONE,
  folds,
  at,
  decimals,
  selected,
  onSelect,
  label,
  wiring = null,
  tools,
}: {
  blocks: readonly Block[];
  root: number;
  /** A draft's parts that are not wired to it. */
  loose?: readonly number[];
  folds: Folds;
  /** The bar whose values are shown, by its place in the answer (undefined: the drawing alone). */
  at: number | undefined;
  decimals: number;
  selected: number | null;
  /** `moved`: by an arrow, which leaves the focus in the drawing. */
  onSelect: (id: number, moved: boolean) => void;
  label: string;
  wiring?: Wiring | null;
  /** Buttons before the zoom's. */
  tools?: ReactNode;
}) {
  const unit = useSettingsStore((s) => s.textScale);
  const [measure, width] = useChartWidth();
  const page = useRef<HTMLDivElement | null>(null);
  const [zoom, setZoom] = useState<number | null>(null);

  const { folded, shown, toggle } = folds;
  const drawing = useMemo(
    () => layOutAll(blocks, root, loose, folded, unit),
    [blocks, root, loose, folded, unit],
  );
  const scale = zoom ?? Math.min(Math.max(width / drawing.width, FIT_LEAST), 1);
  const current = selected !== null && shown.has(selected) ? selected : root;

  // What is in the middle stays there when the zoom or the drawing changes; at first, the result.
  const middle = useRef<readonly [number, number]>([1, 0.5]);
  useLayoutEffect(() => {
    const el = page.current;
    if (el === null) return;
    el.scrollLeft = middle.current[0] * el.scrollWidth - el.clientWidth / 2;
    el.scrollTop = middle.current[1] * el.scrollHeight - el.clientHeight / 2;
  }, [scale, drawing]);

  const dragged = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const drop = () => {
    dragged.current = null;
  };
  const drag = (event: PointerEvent<HTMLDivElement>) => {
    const el = event.currentTarget;
    if (event.buttons === 0) drop(); // let go outside, before the drag had begun
    const from = dragged.current;
    if (from === null) return;
    const [dx, dy] = [event.clientX - from.x, event.clientY - from.y];
    // Captured, the press no longer clicks the block it began on.
    if (!el.hasPointerCapture(event.pointerId)) {
      if (Math.hypot(dx, dy) < DRAG) return;
      el.setPointerCapture(event.pointerId);
    }
    el.scrollLeft = from.left - dx;
    el.scrollTop = from.top - dy;
  };

  // The wire being dragged, to where the pointer is.
  const [wire, setWire] = useState<{ from: number; x: number; y: number } | null>(null);
  const source = wire === null ? undefined : drawing.boxes.find((b) => b.id === wire.from);
  const parts = useMemo(
    () => (wire === null ? NONE : [...reached(blocks, wire.from, () => false)]),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- where the pointer is changes no part
    [blocks, wire?.from],
  );
  const takes = ({ block, pin }: PinRef) => {
    const [to, from] = [blocks[block], wire === null ? undefined : blocks[wire.from]];
    if (to?.edit == null || from === undefined || parts.includes(block)) return false;
    const kind = to.pins[pin]?.takes ?? null;
    return kind === null || kind === (from.kind == null ? 'bool' : 'number');
  };
  const pull = (event: PointerEvent, from: number) => {
    const svg = page.current?.querySelector('svg')?.getBoundingClientRect();
    if (svg === undefined) return;
    setWire({
      from,
      x: (event.clientX - svg.left) / scale,
      y: (event.clientY - svg.top) / scale,
    });
  };
  const letGo = (event: PointerEvent) => {
    setWire(null);
    const over = document
      .elementFromPoint(event.clientX, event.clientY)
      ?.closest('[data-pin]')
      ?.getAttribute('data-pin');
    const [block = NaN, pin = NaN] = (over ?? '').split(' ').map(Number);
    if (over != null && wire !== null && takes({ block, pin }))
      wiring?.onWire({ block, pin }, wire.from);
  };
  /** The input that a click on `net`'s wire is nearest to. */
  const nearest = (event: { clientX: number; clientY: number }, net: number): PinRef | null => {
    const svg = page.current?.querySelector('svg')?.getBoundingClientRect();
    if (svg === undefined) return null;
    const far = (p: { x: number; y: number }) =>
      Math.hypot(p.x - (event.clientX - svg.left) / scale, p.y - (event.clientY - svg.top) / scale);
    const [best] = drawing.boxes
      .flatMap((b) => b.pins.flatMap((p) => (p.block === net ? [{ ...p, block: b.id }] : [])))
      .sort((a, b) => far(a) - far(b));
    return best === undefined ? null : { block: best.block, pin: best.pin };
  };

  const go = (event: KeyboardEvent<SVGSVGElement>) => {
    if (wiring !== null && (event.key === 'Delete' || event.key === 'Backspace')) {
      event.preventDefault();
      wiring.onRemove(current);
      return;
    }
    const box = drawing.boxes.find((b) => b.id === current);
    // Shift+→ is the replay's, Alt+← the browser's.
    if (box === undefined || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey)
      return;
    const beside = drawing.boxes.filter((b) => b.column === box.column).sort((a, b) => a.y - b.y);
    const place = beside.indexOf(box);
    const next = {
      ArrowLeft: () => box.pins.find((p) => p.block !== null)?.block,
      ArrowRight: () => drawing.boxes.find((b) => b.pins.some((p) => p.block === box.id))?.id,
      ArrowUp: () => beside[place - 1]?.id,
      ArrowDown: () => beside[place + 1]?.id,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const id = next();
    if (id == null) return;
    onSelect(id, true);
    event.currentTarget.querySelector<SVGGElement>(`[data-block="${String(id)}"]`)?.focus();
  };
  const zoomBy = (by: number) => {
    setZoom(Math.min(Math.max(scale * by, LEAST), MOST));
  };

  const state = (id: number) => {
    const block = blocks[id];
    const value = block === undefined ? null : valueOf(block, at, decimals).state;
    return value === null ? undefined : STATE_CLASS[value];
  };

  return (
    <div className={styles.schematic}>
      <div className={styles.tools}>
        {tools}
        <IconButton
          label="Zoom the schematic out"
          icon={<ZoomOut size={16} />}
          disabled={scale <= LEAST}
          onClick={() => {
            zoomBy(1 / STEP);
          }}
        />
        <IconButton
          label="Zoom the schematic in"
          icon={<ZoomIn size={16} />}
          disabled={scale >= MOST}
          onClick={() => {
            zoomBy(STEP);
          }}
        />
        <IconButton
          label="Fit the schematic"
          icon={<Maximize2 size={16} />}
          pressed={zoom === null}
          onClick={() => {
            setZoom(null);
          }}
        />
      </div>
      <div
        ref={(el) => {
          page.current = el;
          measure(el);
        }}
        className={styles.page}
        onScroll={({ currentTarget: el }) => {
          middle.current = [
            (el.scrollLeft + el.clientWidth / 2) / el.scrollWidth,
            (el.scrollTop + el.clientHeight / 2) / el.scrollHeight,
          ];
        }}
        onPointerDown={(event) => {
          const el = event.currentTarget;
          if (event.button !== 0) return;
          dragged.current = {
            x: event.clientX,
            y: event.clientY,
            left: el.scrollLeft,
            top: el.scrollTop,
          };
        }}
        onPointerMove={drag}
        onPointerUp={drop}
        onPointerCancel={drop}
      >
        <svg
          width={drawing.width * scale}
          height={drawing.height * scale}
          viewBox={`0 0 ${String(drawing.width)} ${String(drawing.height)}`}
          role="group"
          aria-label={label}
          onKeyDown={go}
          onPointerMove={(event) => {
            if (wire !== null) pull(event, wire.from);
          }}
          onPointerUp={wire === null ? undefined : letGo}
          onPointerCancel={() => {
            setWire(null);
          }}
        >
          {drawing.nets.map((net) => (
            <g key={net.block} className={`${styles.net ?? ''} ${state(net.block) ?? ''}`}>
              <path d={path(net.lines)} />
              {net.dots.map(([x, y]) => (
                <circle key={`${String(x)} ${String(y)}`} cx={x} cy={y} r={3 * unit} />
              ))}
              {wiring !== null && (
                <path
                  className={styles.hit}
                  aria-hidden="true"
                  d={path(net.lines)}
                  onClick={(event) => {
                    const pin = nearest(event, net.block);
                    if (pin !== null) wiring.onPin(pin);
                  }}
                />
              )}
            </g>
          ))}
          {drawing.boxes.map((box) => {
            const block = blocks[box.id];
            if (block === undefined) return null;
            return (
              <SchematicBlock
                key={box.id}
                box={box}
                text={block.text}
                value={valueOf(block, at, decimals)}
                number={block.kind != null}
                memory={block.op === 'latch' || block.op === 'toggle'}
                unit={unit}
                selected={box.id === selected}
                current={box.id === current}
                state={state}
                onSelect={() => {
                  onSelect(box.id, false);
                }}
                fold={
                  box.folded
                    ? {
                        label: `Open the ${plural(box.hidden, 'part')} of ${block.text}`,
                        sign: `+${box.hidden === 0 ? '' : String(box.hidden)}`,
                      }
                    : hasParts(block) && box.id === selected && box.id !== root
                      ? { label: `Fold ${block.text}`, sign: '−' }
                      : null
                }
                onFold={() => {
                  toggle(box.id);
                  onSelect(box.id, true);
                }}
              />
            );
          })}
          {wiring !== null &&
            drawing.boxes.map((box) => {
              const block = blocks[box.id];
              if (block?.edit == null) return null;
              return (
                <SchematicPins
                  key={box.id}
                  box={block.op.startsWith('$') ? { ...box, pins: [] } : box}
                  text={block.text}
                  unit={unit}
                  fits={wire === null ? null : (pin) => takes({ block: box.id, pin })}
                  opened={wiring.opened?.block === box.id ? wiring.opened.pin : null}
                  onPin={(pin) => {
                    wiring.onPin({ block: box.id, pin });
                  }}
                  onWire={
                    box.id === root
                      ? null
                      : (event) => {
                          if (event.button !== 0) return;
                          event.stopPropagation(); // the drawing does not move with it
                          event.currentTarget.setPointerCapture(event.pointerId);
                          pull(event, box.id);
                        }
                  }
                />
              );
            })}
          {wire !== null && source !== undefined && (
            <path
              className={styles.dragged}
              d={path([[source.out.x, source.out.y, wire.x, wire.y]])}
            />
          )}
        </svg>
      </div>
    </div>
  );
}
