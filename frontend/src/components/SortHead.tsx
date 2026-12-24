import { nextSort, type Sort } from './columns.ts';
import styles from './SortHead.module.css';

/** A column's header that sorts by it: up, then down, then the list's own order (XY4, QW4). */
export function SortHead<C extends string>({
  column,
  label,
  name = label,
  sort,
  onSort,
  className,
}: {
  column: C;
  label: string;
  /** The column's name in the tooltip, when the header is short for it. */
  name?: string;
  sort: Sort<C> | null;
  onSort: (sort: Sort<C> | null) => void;
  className?: string | undefined;
}) {
  const on = sort?.column === column ? sort : null;
  return (
    <th
      scope="col"
      className={className}
      aria-sort={on === null ? undefined : on.descending ? 'descending' : 'ascending'}
    >
      <button
        type="button"
        className={styles.sort}
        title={`Sort by ${name} (again: the other way, then the list's order)`}
        onClick={() => {
          onSort(nextSort(sort, column));
        }}
      >
        {label}
        {on === null ? '' : on.descending ? ' ▼' : ' ▲'}
      </button>
    </th>
  );
}
