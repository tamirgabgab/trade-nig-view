import { useState, type ReactNode } from 'react';

/** Each row's height in px: the rows are one line each (`white-space: nowrap`). */
const ROW = 28;
/** Rows drawn above and below the visible ones, so a fast scroll does not show a gap. */
const OVERSCAN = 8;

/**
 * A long table (QB_PLAN performance rule 6) that draws only the rows in view: a scrolling frame
 * of `height` px, spacer rows above and below, and every row `ROW` px high. The header stays on
 * top (sticky in the frame's CSS).
 */
export function VirtualTable({
  label,
  className,
  tableClassName,
  head,
  count,
  row,
  height = 420,
}: {
  label: string;
  className: string | undefined;
  tableClassName: string | undefined;
  head: ReactNode;
  count: number;
  /** The `<tr>` of row `i`. */
  row: (i: number) => ReactNode;
  height?: number;
}) {
  const [top, setTop] = useState(0);
  const first = Math.max(0, Math.floor(top / ROW) - OVERSCAN);
  const last = Math.min(count, Math.ceil((top + height) / ROW) + OVERSCAN);
  const rows: ReactNode[] = [];
  for (let i = first; i < last; i++) rows.push(row(i));
  return (
    <div
      className={className}
      style={{ maxHeight: height, overflowY: 'auto' }}
      tabIndex={0}
      role="region"
      aria-label={label}
      onScroll={(event) => {
        setTop(event.currentTarget.scrollTop);
      }}
    >
      <table className={tableClassName} aria-rowcount={count + 1}>
        <thead>{head}</thead>
        <tbody>
          {first > 0 && <tr aria-hidden style={{ height: first * ROW }} />}
          {rows}
          {last < count && <tr aria-hidden style={{ height: (count - last) * ROW }} />}
        </tbody>
      </table>
    </div>
  );
}
