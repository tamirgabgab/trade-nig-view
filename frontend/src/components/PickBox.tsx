import styles from './Picks.module.css';
import type { RowPicks } from './useRowPicks.ts';

/** A row's checkbox (WV3), over the start of its first cell: on hover, on the row the keyboard is
 *  on, and on every row while one is picked. `stop`: not a Tab stop, where the row is one. */
export function PickBox({
  picks,
  id,
  name,
  stop = false,
}: {
  picks: RowPicks;
  id: string;
  name: string;
  stop?: boolean;
}) {
  return (
    <input
      data-edits=""
      type="checkbox"
      className={styles.box}
      aria-label={`Select ${name}`}
      tabIndex={stop ? -1 : undefined}
      checked={picks.has(id)}
      onMouseDown={(event) => {
        event.preventDefault(); // the focus stays, so the list's keys go on
      }}
      onClick={(event) => {
        event.stopPropagation(); // the row's own click charts it
      }}
      onChange={(event) => {
        picks.pick(id, (event.nativeEvent as globalThis.MouseEvent).shiftKey);
      }}
    />
  );
}
