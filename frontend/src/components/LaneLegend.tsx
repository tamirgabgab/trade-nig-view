import { ChevronDown, ChevronRight, X } from 'lucide-react';
import { Fragment, type CSSProperties } from 'react';

import type { Lane, LaneMark } from '../api/lanes.ts';
import { LANE_HEAD, LANE_ROW } from '../chart/laneLayer.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { format, plural } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import styles from './LaneLegend.module.css';
import type { LogicLanes } from './useLogicLanes.ts';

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

/** The sides' values on a bar: the one that moves, or both: "(56.20 / 55.10)"; '' without. */
function valuesOf(lane: Lane, at: number, decimals: number): string {
  const text = (side: Lane['left']) => {
    const v = side?.[at];
    return v == null ? null : format(v, lane.kind, lane.kind === 'price' ? { decimals } : {});
  };
  const sides = [text(lane.left), text(lane.right)].filter((x) => x !== null);
  return sides.length === 0 ? '' : `(${sides.join(' / ')})`;
}

/** The Logic analyzer's legend (LK9): what is read, then a row beside each lane (a click folds or
 *  opens its parts) with its state and values on the bar, and the firing on it with its reason. */
export function LaneLegend({ lanes: shown, index, decimals, height }: LaneLegendProps) {
  const { open, toggle, setSkip } = useLaneStore.getState();
  const at = shown.places[index];
  const mark = at === undefined ? undefined : shown.marks.get(at);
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
            const [sign, state] = STATE[at === undefined ? '' : lane.states.charAt(at)] ?? [
              '·',
              'The rule has no such bar',
            ];
            const label = (
              <>
                <span className={styles.state} data-state={sign} title={state}>
                  {sign}
                </span>
                <span className={styles.label} title={lane.label}>
                  {lane.label}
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
