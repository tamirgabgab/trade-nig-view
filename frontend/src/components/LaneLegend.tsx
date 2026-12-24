import { ChevronDown, ChevronRight, Search, X } from 'lucide-react';
import { Fragment, useCallback, useState, type CSSProperties } from 'react';

import type { Lane, LaneMark } from '../api/lanes.ts';
import { LANE_HEAD, LANE_ROW } from '../chart/laneLayer.ts';
import { useFindStore } from '../store/findStore.ts';
import { nameOf } from '../store/laneLooks.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { format, plural } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import { LaneEditor } from './LaneEditor.tsx';
import styles from './LaneLegend.module.css';
import { stateAt, type LogicLanes } from './useLogicLanes.ts';

const STATE: Record<string, readonly [string, string]> = {
  '1': ['1', 'True'],
  '0': ['0', 'False'],
  '-': ['–', 'Undecided: a value it reads is missing'],
};
const GLYPH: Record<LaneMark['kind'], string> = { fired: '▲', would: '△', swallowed: '×' };
/** The legend's place in the pane, and a level's indent: the rows start at the pane's edge. */
const LEFT = 12;
const INDENT = 10;
/** A row the canvas draws beside, on the same height. */
const ROW: CSSProperties = { height: LANE_ROW, paddingLeft: LEFT };

interface LaneLegendProps {
  lanes: LogicLanes;
  /** The bar under the crosshair, else the last one. */
  index: number;
  decimals: number;
  /** The pane's height, px: the rows past it are cut (undefined: not laid out yet). */
  height: number | undefined;
}

/** What a lane's `value` on a bar is shown as, and in words. */
function signOf(lane: Lane, value: string): readonly [string, string] {
  if (value === '') return ['·', 'The rule has no such bar'];
  if (lane.machine != null)
    return value === '-'
      ? ['x', 'Not known: the bars before it do not tell its state']
      : [lane.machine.names[+value] ?? '', 'Its state after the bar’s close'];
  return lane.bits == null
    ? (STATE[value] ?? ['·', 'The rule has no such bar'])
    : [value, 'The bus’s value'];
}

/** The sides' values on a bar: the one that moves, or both: "(56.20 / 55.10)"; '' without. */
function valuesOf(lane: Lane, at: number, decimals: number): string {
  const text = (side: Lane['left']) => {
    const v = side?.[at];
    return v == null ? null : format(v, lane.kind, lane.kind === 'price' ? { decimals } : {});
  };
  const sides = [text(lane.left), text(lane.right)].filter((x) => x !== null);
  return sides.length === 0 ? '' : `(${sides.join(' / ')})`;
}

/** Under the pointer, what a row stands for: a condition's own words, or a bus's lanes in order. */
function hintOf({ look }: LogicLanes, lane: Lane, at: number | undefined): string {
  return lane.bits == null
    ? lane.label
    : lane.bits
        .map((bit) => {
          const state = at === undefined ? '' : ` = ${STATE[bit.states.charAt(at)]?.[1] ?? ''}`;
          return `${nameOf(look, bit)}${state}`;
        })
        .join('\n');
}

/** The Logic analyzer's legend (LK9): what is read, then a row beside each lane: its colour (a
 *  click edits its look, LK9b), its state and values on the bar and its name (a click folds or
 *  opens its parts); and the firing on the bar with its reason. */
export function LaneLegend({ lanes: shown, index, decimals, height }: LaneLegendProps) {
  const { open, toggle, setSkip } = useLaneStore.getState();
  const watcher = useLaneStore((s) => s.target?.kind === 'watcher');
  const [editing, setEditing] = useState<number | null>(null);
  const close = useCallback(() => {
    setEditing(null);
  }, []);
  if (editing !== null && shown.message !== null) setEditing(null); // its lane is not on screen
  const { places } = shown;
  const own = places[index];
  const mark = own === undefined ? undefined : shown.marks.get(own);
  // A machine steps when a bar closes: while the last one forms, it stands where that left it.
  const stands = shown.lanes[0]?.machine != null && index === places.length - 1;
  const at = own ?? (stands ? places.findLast((p) => p !== undefined) : undefined);
  return (
    <section className={styles.lanes} aria-label="Logic analyzer" style={{ maxHeight: height }}>
      <div className={styles.head} style={{ height: LANE_HEAD }}>
        <strong className={styles.title} title={shown.title}>
          {shown.title}
        </strong>
        <span className={styles.note}>
          {shown.reads}
          {shown.match !== null && shown.message === null && ` (${shown.match.note})`}
        </span>
        {shown.match !== null && (
          <button type="button" className={styles.link} onClick={shown.match.run}>
            {shown.match.label}
          </button>
        )}
        {shown.message === null && <span className={styles.note}>{shown.key}</span>}
        {watcher && shown.message === null && (
          <IconButton
            className={styles.close}
            label="Find its firings"
            icon={<Search size={14} />}
            tooltipSide="right"
            onClick={() => {
              useFindStore.getState().show(true);
            }}
          />
        )}
        <IconButton
          className={styles.close}
          label="Close the Logic analyzer"
          icon={<X size={14} />}
          tooltipSide="right"
          onClick={() => {
            open(null);
          }}
        />
      </div>
      {shown.message !== null ? (
        <p className={styles.message} role="status">
          {shown.message}
        </p>
      ) : (
        <ul className={styles.list}>
          {shown.lanes.map((lane, k) => {
            const [sign, state] = signOf(
              lane,
              at === undefined ? '' : stateAt(lane, at, shown.look),
            );
            const label = (
              <>
                <span className={styles.state} data-state={sign} title={state}>
                  {sign}
                </span>
                <span className={styles.label} title={hintOf(shown, lane, at)}>
                  {nameOf(shown.look, lane)}
                </span>
              </>
            );
            return (
              <Fragment key={lane.id}>
                <li
                  className={k === 0 ? styles.rule : undefined}
                  data-lane={lane.id}
                  style={{ ...ROW, paddingLeft: LEFT + lane.depth * INDENT }}
                >
                  <LaneEditor
                    shown={shown}
                    lane={lane}
                    open={editing === lane.id}
                    onEdit={setEditing}
                    onClose={close}
                  />
                  {lane.folds ? (
                    <button
                      type="button"
                      className={styles.fold}
                      aria-expanded={lane.open}
                      onClick={() => {
                        toggle(lane.id);
                      }}
                    >
                      {label}
                      {lane.open ? (
                        <ChevronDown size={12} aria-hidden="true" />
                      ) : (
                        <ChevronRight size={12} aria-hidden="true" />
                      )}
                    </button>
                  ) : (
                    label
                  )}
                  {at !== undefined && (
                    <span className={styles.value}>{valuesOf(lane, at, decimals)}</span>
                  )}
                </li>
                {k === 0 && (
                  <li className={styles.marks} data-mark={mark?.kind} style={ROW}>
                    {mark === undefined ? 'Firings' : `${GLYPH[mark.kind]} ${mark.text}`}
                  </li>
                )}
              </Fragment>
            );
          })}
          {shown.more + shown.skip > 0 && (
            <li style={ROW}>
              <button
                type="button"
                className={styles.link}
                onClick={() => {
                  // The rule's lane stays: the others are passed over.
                  setSkip(shown.more > 0 ? shown.skip + shown.lanes.length - 1 : 0);
                }}
              >
                {shown.more > 0
                  ? `+ ${plural(shown.more, 'more lane')}`
                  : 'Back to the first lanes'}
              </button>
            </li>
          )}
        </ul>
      )}
    </section>
  );
}
