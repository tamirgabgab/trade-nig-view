import { useState } from 'react';

import type { ScreenColumn, ScreenHit, ScreenResult } from '../api/screens.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { csvFileName } from '../components/csv.ts';
import { screenLeftOut, screenRows } from '../components/csvTables.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { PickBar } from '../components/PickBar.tsx';
import { PickBox } from '../components/PickBox.tsx';
import rowPicks from '../components/Picks.module.css';
import { Sparkline } from '../components/Sparkline.tsx';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useRowPicks } from '../components/useRowPicks.ts';
import { WallButton } from '../components/WallButton.tsx';
import planner from '../planner/Planner.module.css';
import styles from './Screener.module.css';
import { KINDS, sortBy } from './screenValues.ts';

/** The columns that are a gain or a loss: the day's change and its gap. */
const MOVES = new Set(['change_pct', 'gap_pct']);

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
  return sortBy(
    rows,
    (r) => (key === 'symbol' ? symbolName(r.symbol) : key === 'time' ? r.time : r.values[key]),
    up,
  );
}

/**
 * A screen's result (LP9): a row per symbol that passes, with every value its filters read,
 * sorted by any column (a header's click; again: the other way); a symbol opens its chart; the
 * symbols shown go to the active watchlist, or the rows picked to any (WV3); and the symbols left
 * out, each with why.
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
  const picks = useRowPicks(
    rows.map((r) => ({ id: r.symbol, symbol: r.symbol })),
    result.computed_at,
  );
  const header = (id: string, label: string, num = false) => (
    <th
      key={id}
      scope="col"
      className={num ? styles.num : undefined}
      aria-sort={key === id ? (up ? 'ascending' : 'descending') : 'none'}
    >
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
        <WallButton source={{ kind: 'screener' }} disabled={n === 0} />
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
          <table
            className={`${planner.table} ${rowPicks.list}`}
            aria-label="Screen results"
            data-picking={picks.symbols.length > 0 ? '' : undefined}
          >
            <thead>
              <tr>
                {header('symbol', 'Symbol')}
                <th scope="col" className={styles.spark}>
                  <span className="visually-hidden">Last 20 days</span>
                </th>
                {header('time', 'Last bar')}
                {result.columns.map((c) => header(c.key, c.label, c.kind !== 'label'))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.symbol} {...picks.row(r.symbol)}>
                  <th scope="row">
                    <SymbolButton symbol={r.symbol} onOpen={onOpen} />
                    <PickBox picks={picks} id={r.symbol} name={symbolName(r.symbol)} />
                  </th>
                  <td>
                    <Sparkline values={r.spark ?? []} />
                  </td>
                  <td>{datesIn(r.time)}</td>
                  {result.columns.map((c) => (
                    <td key={c.key} className={c.kind === 'label' ? undefined : styles.num}>
                      {MOVES.has(c.key) ? (
                        <Gain value={Number(r.values[c.key] ?? 0)} text={cell(c, r)} />
                      ) : (
                        cell(c, r)
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <PickBar picks={picks} />
      {result.left_out.length > 0 && (
        <>
          <ul className={styles.left} aria-label="Left out">
            {result.left_out.map((x) => (
              <li key={x.symbol}>
                <strong>{symbolName(x.symbol)}</strong>: {x.reason}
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
