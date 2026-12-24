import { ChevronRight } from 'lucide-react';
import { Fragment, useState, type ReactNode } from 'react';

import styles from './Planner.module.css';

/** A column: its header, a row's cell, and the cell of a year of rows (empty without one). */
export type PlannerColumn<T> = [
  header: string,
  cell: (row: T, index: number) => ReactNode,
  year?: (rows: T[]) => ReactNode,
];

/** No more rows than a year of months: nothing to fold. */
const FOLD_FROM = 13;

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
}

/** The rows by their calendar year, in the rows' order. */
function byYear<T>(rows: T[], dayOf: (row: T) => string): Map<string, T[]> {
  const years = new Map<string, T[]>();
  for (const row of rows) {
    const year = dayOf(row).slice(0, 4);
    const kept = years.get(year);
    if (kept === undefined) years.set(year, [row]);
    else kept.push(row);
  }
  return years;
}

/** A read-only results table. */
export function PlannerTable<T>({
  label,
  columns,
  rows,
  scroll = false,
  dayOf,
  yearNote,
}: PlannerTableProps<T>) {
  const [open, setOpen] = useState<string[]>([]);
  // What scrolls is reached from the keyboard, to scroll it with the arrows (WCAG 2.1.1).
  const focus = { tabIndex: 0, role: 'region', 'aria-label': label };
  const lines = (some: T[]) =>
    some.map((row, index) => (
      <tr key={index}>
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
                    <tr className={styles.year}>
                      {columns.map(([header, , total], index) => (
                        <td key={header}>
                          {index === 0 ? (
                            <button
                              type="button"
                              aria-expanded={shown}
                              onClick={() => {
                                setOpen(shown ? open.filter((y) => y !== year) : [...open, year]);
                              }}
                            >
                              <ChevronRight size={14} aria-hidden />
                              {year}
                            </button>
                          ) : (
                            total?.(within)
                          )}
                        </td>
                      ))}
                    </tr>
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
