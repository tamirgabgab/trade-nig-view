import { useState } from 'react';

import type { ScreenColumn, ScreenHit, ScreenResult } from '../api/screens.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { csvFileName } from '../components/csv.ts';
import { screenLeftOut, screenRows } from '../components/csvTables.ts';
import { format, type FormatKind } from '../components/formatNumber.ts';
import backtest from '../components/BacktestPanel.module.css';
import planner from '../planner/Planner.module.css';
import styles from './Screener.module.css';

const KINDS: Record<Exclude<ScreenColumn['kind'], 'label'>, FormatKind> = {
  price: 'price',
  pct: 'percent',
  ratio: 'ratio',
  count: 'count',
  volume: 'volume',
  days: 'number',
};

function cell(column: ScreenColumn, row: ScreenHit): string {
  const value = row.values[column.key];
  if (typeof value === 'string') return value;
  if (column.kind === 'label') return '—';
  // A price shows its symbol's tick.
  return format(
    value,
    KINDS[column.kind],
    column.kind === 'price' ? { decimals: row.decimals } : {},
  );
}

/** Sorted by `key`: numbers by value, names by name, an empty value last either way. */
function sorted(rows: readonly ScreenHit[], key: string | null, up: boolean): ScreenHit[] {
  if (key === null) return [...rows];
  const of = (r: ScreenHit) =>
    key === 'symbol' ? r.symbol : key === 'time' ? r.time : r.values[key];
  return [...rows].sort((a, b) => {
    const x = of(a);
    const y = of(b);
    if (x === null || x === undefined) return y === null || y === undefined ? 0 : 1;
    if (y === null || y === undefined) return -1;
    const order =
      typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return up ? order : -order;
  });
}

/**
 * A screen's result (LP9): a row per symbol that passes, with every value its filters read,
 * sorted by any column (a header's click; again: the other way); a symbol opens its chart; the
 * symbols shown go to the active watchlist; and the symbols left out, each with why.
 */
export function ScreenResults({
  result,
  screen,
  watchlist,
  onOpen,
  onAdd,
}: {
  result: ScreenResult;
  /** The screen's name, in the files' names; null: an unnamed draft. */
  screen: string | null;
  /** The watchlist on the chart's side; null: none to add to. */
  watchlist: string | null;
  onOpen: (symbol: string) => void;
  onAdd: (symbols: string[]) => void;
}) {
  const [key, setKey] = useState<string | null>(null);
  const [up, setUp] = useState(true);
  const rows = sorted(result.rows, key, up);
  const header = (id: string, label: string) => (
    <th key={id} scope="col" aria-sort={key === id ? (up ? 'ascending' : 'descending') : 'none'}>
      <button
        type="button"
        className={styles.sort}
        onClick={() => {
          setUp(key === id ? !up : true);
          setKey(id);
        }}
      >
        {label}
        {key === id ? (up ? ' ▲' : ' ▼') : ''}
      </button>
    </th>
  );
  const n = result.rows.length;
  return (
    <>
      <div className={styles.bar}>
        <p className={planner.note} role="status">
          {format(n, 'count')} of {format(result.total, 'count')} symbols pass;{' '}
          {format(result.failed, 'count')} do not; {format(result.left_out.length, 'count')} left
          out. Computed {datesIn(result.computed_at.slice(0, 10))}{' '}
          {result.computed_at.slice(11, 16)} UTC, on each symbol&apos;s last closed daily bar.
          {result.partial ? ' Stopped: only the symbols reached so far.' : ''}
        </p>
        <Button
          disabled={n === 0 || watchlist === null}
          onClick={() => {
            onAdd(rows.map((r) => r.symbol));
          }}
        >
          Add to {watchlist ?? 'a watchlist'}
        </Button>
        {n > 0 && (
          <CsvButton
            name="screen results"
            // In the order shown (the table's sort).
            table={() => screenRows(result, rows)}
            file={() => csvFileName(['screener', screen])}
          />
        )}
      </div>
      {n > 0 && (
        <div className={planner.tableFrame}>
          <table className={planner.table} aria-label="Screen results">
            <thead>
              <tr>
                {header('symbol', 'Symbol')}
                {header('time', 'Last bar')}
                {result.columns.map((c) => header(c.key, c.label))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.symbol}>
                  <th scope="row">
                    <button
                      type="button"
                      className={backtest.pick}
                      title={`Open ${r.symbol} on the chart`}
                      onClick={() => {
                        onOpen(r.symbol);
                      }}
                    >
                      {r.symbol}
                    </button>
                  </th>
                  <td>{datesIn(r.time)}</td>
                  {result.columns.map((c) => (
                    <td key={c.key}>{cell(c, r)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {result.left_out.length > 0 && (
        <>
          <ul className={styles.left} aria-label="Left out">
            {result.left_out.map((x) => (
              <li key={x.symbol}>
                <strong>{x.symbol}</strong>: {x.reason}
              </li>
            ))}
          </ul>
          <CsvButton
            name="symbols left out"
            table={() => screenLeftOut(result)}
            file={() => csvFileName(['screener', screen, 'left-out'])}
          />
        </>
      )}
      <p className={planner.note}>Values of the past, not advice.</p>
    </>
  );
}
