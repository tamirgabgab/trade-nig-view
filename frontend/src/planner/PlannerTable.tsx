import { Fragment, useState, type ReactNode } from 'react';

import styles from './Planner.module.css';
import { byYear, FOLD_FROM } from './byYear.ts';
import { YearRow } from './YearRow.tsx';

/** A column: its header, a row's cell, and the cell of a year of rows (empty without one). */
export type PlannerColumn<T> = [
  header: string,
  cell: (row: T, index: number) => ReactNode,
  year?: (rows: T[]) => ReactNode,
];

interface PlannerTableProps<T> {
  label: string;
  columns: PlannerColumn<T>[];
  rows: T[];
  /** In a pane of its own height that scrolls both ways, its header held. */
  scroll?: boolean;
  /** The day of a row: more rows than a year of months are folded into a row a year, which opens
   *  to them (UI1). The first column names the year. */
  dayOf?: (row: T) => string;
  /** What a year's row holds, said over the table once the rows are folded. */
  yearNote?: string;
  /** A day whose rows are marked, its year opened as it is asked for (a new object asks again). */
  marked?: { day: string } | null;
}

/** A read-only results table. */
export function PlannerTable<T>({
  label,
  columns,
  rows,
  scroll = false,
  dayOf,
  yearNote,
  marked = null,
}: PlannerTableProps<T>) {
  const [open, setOpen] = useState<string[]>([]);
  const [seen, setSeen] = useState<typeof marked>(null);
  if (marked !== seen) {
    setSeen(marked);
    if (marked !== null) setOpen([...open, marked.day.slice(0, 4)]);
  }
  // What scrolls is reached from the keyboard, to scroll it with the arrows (WCAG 2.1.1).
  const focus = { tabIndex: 0, role: 'region', 'aria-label': label };
  const lines = (some: T[]) =>
    some.map((row, index) => (
      <tr key={index} aria-current={(marked !== null && dayOf?.(row) === marked.day) || undefined}>
        {columns.map(([header, cell]) => (
          <td key={header}>{cell(row, index)}</td>
        ))}
      </tr>
    ));
  const years = dayOf !== undefined && rows.length >= FOLD_FROM ? byYear(rows, dayOf) : null;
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
          {years === null
            ? lines(rows)
            : [...years].map(([year, within]) => {
                const shown = open.includes(year);
                return (
                  <Fragment key={year}>
                    <YearRow
                      year={year}
                      shown={shown}
                      onToggle={() => {
                        setOpen(shown ? open.filter((y) => y !== year) : [...open, year]);
                      }}
                    >
                      {columns.slice(1).map(([header, , total]) => (
                        <td key={header}>{total?.(within)}</td>
                      ))}
                    </YearRow>
                    {shown && lines(within)}
                  </Fragment>
                );
              })}
        </tbody>
      </table>
    </div>
  );
  return (
    <>
      {years !== null && yearNote !== undefined && <p className={styles.note}>{yearNote}</p>}
      {scroll ? (
        <div className={styles.scroll} {...focus}>
          {table}
        </div>
      ) : (
        table
      )}
    </>
  );
}
