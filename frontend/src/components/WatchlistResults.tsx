import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useWatchlistRun, type SymbolRun, type WatchlistQuery } from '../api/watchlistRuns.ts';
import styles from './BacktestPanel.module.css';
import { EquityChart } from './EquityChart.tsx';
import f from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format, formatFraction } from './formatNumber.ts';
import { MetricsTable } from './MetricsTable.tsx';
import { SectorResults } from './SectorResults.tsx';
import { datesIn } from './calendar.ts';
import { SegmentedControl } from './SegmentedControl.tsx';
import { symbolName } from './symbolName.ts';

const ratio = (v: number | null | undefined) => format(v, 'ratio');

/** The symbols table's columns: a header, the value it sorts by and how it shows. */
const COLUMNS: [
  string,
  (r: SymbolRun) => number | null | undefined,
  (v: number | null | undefined) => string,
][] = [
  ['Net annual', (r) => r.strategy?.cagr, formatFraction],
  ['Total return', (r) => r.strategy?.total_return, formatFraction],
  ['Max drawdown', (r) => r.strategy?.max_drawdown, formatFraction],
  ['Sharpe', (r) => r.strategy?.sharpe, ratio],
  ['Trades', (r) => r.strategy?.trades, (v) => format(v, 'count')],
  ['Win rate', (r) => r.strategy?.win_rate, formatFraction],
  ['Buy & hold', (r) => r.buy_and_hold?.cagr, formatFraction],
  ['Deflated Sharpe', (r) => r.deflated_sharpe, formatFraction],
];

/**
 * A watchlist run (B5): each symbol's results, sortable by any column (a click; again: the other
 * way), the skipped symbols under them; or the portfolio of the runs on one capital, in equal
 * weight or in risk parity, against buy-and-hold of the symbols in equal weight; or the same runs
 * by sector (E4, `SectorResults`).
 */
export function WatchlistResults({
  query,
  view,
  height,
  zone,
}: {
  query: WatchlistQuery;
  view: 'symbols' | 'portfolio' | 'sectors';
  height: number;
  zone: string;
}) {
  const result = useWatchlistRun(query);
  const [sort, setSort] = useState<[number, 1 | -1]>([0, -1]);
  const [parity, setParity] = useState(false);
  const r = result.data;
  if (result.isFetching && r === undefined) {
    return (
      <p className={f.note} role="status">
        Running the strategy on {query.symbols.length} symbols: seconds…
      </p>
    );
  }
  if (result.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(result.error)}
      </p>
    );
  }
  if (r === undefined) return null;

  // One choice for the All symbols together and the Sectors tabs: it stays when the tab changes.
  const weighting = (
    <SegmentedControl
      label="Weighting"
      options={[
        { value: 'equal', label: 'Equal weight' },
        { value: 'parity', label: 'Risk parity' },
      ]}
      value={parity ? 'parity' : 'equal'}
      onChange={(v) => {
        setParity(v === 'parity');
      }}
    />
  );
  if (view === 'sectors') {
    return (
      <>
        {weighting}
        <SectorResults run={r} query={query} parity={parity} height={height} zone={zone} />
      </>
    );
  }
  if (view === 'portfolio') {
    const p = r.portfolios[parity ? 1 : 0];
    if (p === undefined) return null;
    const ran = r.symbols.filter((s) => s.note === null || s.note === undefined).length;
    // The parity reads the forecast the run sized by, when it sized by one (E6: maybe HAR-RV).
    const calc = query.settings.calc;
    const paid = calc?.cash_interest === true ? calc.risk_free_pct : 0;
    const forecast = query.strategy.sizing?.forecast === 'har_rv' ? 'HAR-RV' : 'HAR';
    return (
      <>
        {weighting}
        <EquityChart
          time={p.time}
          equity={p.equity}
          held={p.buy_and_hold_equity}
          split={null}
          capital={query.settings.capital}
          height={height - 40}
          zone={zone}
        />
        <p className={f.note}>
          {ran} symbols on one capital: each entry takes{' '}
          {parity
            ? `its share of a ${String(query.target_volatility_pct)}% volatility a year (by its ${forecast} forecast, assuming full correlation)`
            : `1/${String(ran)}`}{' '}
          of the equity at the last close, at most the cash; idle cash earns{' '}
          {paid > 0 ? `${format(paid, 'percent')} a year` : 'nothing'}. {p.strategy.trades}{' '}
          allocations; {p.skipped} entries not taken (no cash left, or no forecast yet). Against
          equal-weight buy-and-hold of the symbols.
        </p>
        <MetricsTable label="All symbols together" strategy={p.strategy} held={p.buy_and_hold} />
      </>
    );
  }

  const [by, way] = sort;
  const value = COLUMNS[by]?.[1] ?? (() => null);
  const ran = r.symbols.filter((s) => s.strategy !== null && s.strategy !== undefined);
  const rows = [...ran].sort((a, b) => {
    const [x, y] = [value(a), value(b)];
    if (x === null || x === undefined) return y === null || y === undefined ? 0 : 1;
    if (y === null || y === undefined) return -1;
    return way * (x - y);
  });
  // The measured spread (A4b) is charged where a symbol's table is sampled: say on how many.
  const asked = query.settings.spread !== 'off' && isIntraday(r.interval);
  const charged = ran.filter((s) => s.spread !== null && s.spread !== undefined).length;
  // A sizing by the HAR-RV forecast (E6) opens nothing where the forecast has no value.
  const unsized = ran.filter((s) => typeof s.volatility_note === 'string');
  // The auction fills (E7) take the bar's price where a session's auction is missing.
  const missed = ran.filter((s) => typeof s.auction_note === 'string');
  // A recorded trading halt (E8) moves the fills it covers to the first price after it.
  const halted = ran.filter((s) => typeof s.halt_note === 'string');
  return (
    <>
      {unsized.length > 0 && (
        <p className={f.note} role="status">
          No HAR-RV forecast to size by on {unsized.length} of {ran.length} symbols:{' '}
          {unsized.map((s) => s.volatility_note).join('; ')}. Their entries opened nothing; no other
          forecast was used in its place.
        </p>
      )}
      {missed.length > 0 && (
        <p className={f.note} role="status">
          Auction fills on {missed.length} of {ran.length} symbols:{' '}
          {missed.map((s) => `${symbolName(s.symbol)}: ${String(s.auction_note)}`).join('; ')}.
        </p>
      )}
      {halted.length > 0 && (
        <p className={f.note} role="status">
          Trading halts on {halted.length} of {ran.length} symbols:{' '}
          {halted.map((s) => `${symbolName(s.symbol)}: ${String(s.halt_note)}`).join('; ')}.
        </p>
      )}
      {asked && (
        <p className={f.note}>
          The measured spread was charged on {charged} of {ran.length} symbols
          {charged < ran.length
            ? ': the others have no sampled spread table yet (sampling has started where Alpaca serves their quotes).'
            : '.'}
        </p>
      )}
      <table className={`${f.table} ${styles.wide}`} aria-label="Symbols">
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">From</th>
            {COLUMNS.map(([label], i) => (
              <th
                key={label}
                scope="col"
                aria-sort={i === by ? (way === 1 ? 'ascending' : 'descending') : undefined}
              >
                <button
                  type="button"
                  className={styles.pick}
                  onClick={() => {
                    setSort([i, i === by ? (-way as 1 | -1) : -1]);
                  }}
                >
                  {label}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.symbol}>
              <th scope="row">{symbolName(s.symbol)}</th>
              <td>
                {typeof s.first === 'number'
                  ? formatBarTime(s.first, zone)
                  : datesIn(s.first ?? '')}
              </td>
              {COLUMNS.map(([label, get, show]) => (
                <td
                  key={label}
                  title={
                    label === 'Deflated Sharpe'
                      ? `${String(s.trials ?? 0)} configurations tried`
                      : undefined
                  }
                >
                  {show(get(s))}
                </td>
              ))}
            </tr>
          ))}
          {r.symbols
            .filter((s) => s.note !== null && s.note !== undefined)
            .map((s) => (
              <tr key={s.symbol}>
                <th scope="row">{symbolName(s.symbol)}</th>
                <td colSpan={COLUMNS.length + 1}>{s.note}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </>
  );
}
