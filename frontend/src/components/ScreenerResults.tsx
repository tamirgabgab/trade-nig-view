import { useState } from 'react';

import { isInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useScreen, type ScreenQuery, type ScreenRow } from '../api/watchlistRuns.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import styles from './BacktestPanel.module.css';
import f from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { formatFraction } from './formatNumber.ts';
import { NumberField } from './NumberField.tsx';
import { datesIn } from './calendar.ts';
import fieldStyles from './Field.module.css';

const REGIMES = ['any', 'trend', 'random', 'reversion'] as const;

/** The signals a row fires on its last closed bar, in words. */
function signalsText(r: ScreenRow): string {
  const fired = [
    r.long_entry && 'long entry',
    r.long_exit && 'long exit',
    r.short_entry && 'short entry',
    r.short_exit && 'short exit',
  ].filter((x) => x !== false);
  return fired.join(', ') || '—';
}

/**
 * The screener (B5): each symbol of the watchlist on its last closed bar: the strategy's signals
 * there, its last entry, the market regime and the volatility percentile, and the forecast's P(up)
 * when asked; filtered by them. A symbol's button opens its chart with the strategy's signals.
 */
export function ScreenerResults({ query, zone }: { query: ScreenQuery; zone: string }) {
  const result = useScreen(query);
  const [regime, setRegime] = useState<(typeof REGIMES)[number]>('any');
  const [low, setLow] = useState(0);
  const [high, setHigh] = useState(100);
  const [pUp, setPUp] = useState(0);
  const [firing, setFiring] = useState(false);
  const r = result.data;
  if (result.isFetching && r === undefined) {
    return (
      <p className={f.note} role="status">
        Screening {query.symbols.length} symbols
        {query.forecast ? ', with a forecast each: seconds a symbol' : ''}…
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

  const open = (symbol: string) => {
    const chart = useChartStore.getState();
    chart.setSymbol(symbol);
    if (isInterval(r.interval)) chart.setInterval(r.interval);
    useStrategyStore.getState().setShow(true);
  };
  const ok = (x: ScreenRow) => {
    const v = x.volatility_percentile;
    return (
      (regime === 'any' || x.regime === regime) &&
      (v === null || v === undefined || (v >= low && v <= high)) &&
      (!query.forecast || (x.p_up ?? 0) >= pUp) &&
      (!firing || signalsText(x) !== '—')
    );
  };
  const ran = r.rows.filter((x) => x.note === null || x.note === undefined);
  const rows = ran.filter(ok);

  return (
    <>
      <div className={styles.columns}>
        <label className={`${fieldStyles.field} ${fieldStyles.inline}`}>
          Regime
          <select
            value={regime}
            onChange={(event) => {
              setRegime(event.target.value as (typeof REGIMES)[number]);
            }}
          >
            {REGIMES.map((x) => (
              <option key={x} value={x}>
                {x}
              </option>
            ))}
          </select>
        </label>
        <NumberField
          inline
          label="Volatility pct. from"
          value={low}
          min={0}
          max={100}
          step={5}
          onCommit={setLow}
        />
        <NumberField inline label="to" value={high} min={0} max={100} step={5} onCommit={setHigh} />
        {query.forecast && (
          <NumberField
            inline
            label="P(up) at least"
            value={pUp}
            min={0}
            max={1}
            step={0.05}
            onCommit={setPUp}
          />
        )}
        <label className={f.check}>
          <input
            type="checkbox"
            checked={firing}
            onChange={(event) => {
              setFiring(event.target.checked);
            }}
          />
          Signals only
        </label>
      </div>
      <table className={`${f.table} ${styles.wide}`} aria-label="Screener">
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">Last closed bar</th>
            <th scope="col">Signals</th>
            <th scope="col">Last entry</th>
            <th scope="col">Regime</th>
            <th scope="col">Volatility pct.</th>
            {query.forecast && <th scope="col">P(up)</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((x) => (
            <tr key={x.symbol}>
              <th scope="row">
                <button
                  type="button"
                  className={styles.pick}
                  title={`Open ${x.symbol} with the strategy's signals`}
                  onClick={() => {
                    open(x.symbol);
                  }}
                >
                  {x.symbol}
                </button>
              </th>
              <td>
                {typeof x.time === 'number' ? formatBarTime(x.time, zone) : datesIn(x.time ?? '')}
              </td>
              <td>{signalsText(x)}</td>
              <td>
                {x.last_entry === null || x.last_entry === undefined
                  ? '—'
                  : `${x.last_entry.side}, ${String(x.last_entry.bars_ago)} bars ago`}
              </td>
              <td>{x.regime ?? '—'}</td>
              <td>
                {x.volatility_percentile === null || x.volatility_percentile === undefined
                  ? '—'
                  : x.volatility_percentile.toFixed(0)}
              </td>
              {query.forecast && <td>{formatFraction(x.p_up)}</td>}
            </tr>
          ))}
          {r.rows
            .filter((x) => x.note !== null && x.note !== undefined)
            .map((x) => (
              <tr key={x.symbol}>
                <th scope="row">{x.symbol}</th>
                <td colSpan={query.forecast ? 6 : 5}>{x.note}</td>
              </tr>
            ))}
        </tbody>
      </table>
      <p className={f.note}>
        {rows.length} of {ran.length} symbols pass the filters. The last closed bar only: a bar
        still forming is left out. Signals of the past, not advice.
      </p>
    </>
  );
}
