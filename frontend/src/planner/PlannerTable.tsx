import styles from './Planner.module.css';

/** A column: its header and the text of a row's cell. */
export type PlannerColumn<T> = [header: string, cell: (row: T, index: number) => string];

interface PlannerTableProps<T> {
  label: string;
  columns: PlannerColumn<T>[];
  rows: T[];
  /** In a pane of its own height that scrolls both ways, its header held. */
  scroll?: boolean;
}

/** A read-only results table. */
export function PlannerTable<T>({ label, columns, rows, scroll = false }: PlannerTableProps<T>) {
  // What scrolls is reached from the keyboard, to scroll it with the arrows (WCAG 2.1.1).
  const focus = { tabIndex: 0, role: 'region', 'aria-label': label };
  const table = (
    // The frame scrolls sideways when the table is wider than its column.
    <div className={styles.tableFrame} {...(scroll ? {} : focus)}>
      <table className={styles.table} aria-label={label}>
        <thead>
          <tr>
            {columns.map(([header]) => (
              <th key={header}>{header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map(([header, cell]) => (
                <td key={header}>{cell(row, index)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return scroll ? (
    <div className={styles.scroll} {...focus}>
      {table}
    </div>
  ) : (
    table
  );
}
